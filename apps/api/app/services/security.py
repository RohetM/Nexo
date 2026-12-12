import os
import re
from pathlib import Path
from typing import Dict, Any
from app.core.config import settings
from app.core.logging import logger

OPENAI_KEY_REGEX = re.compile(r'\b(sk-[a-zA-Z0-9\-]{32,})\b')
TELEGRAM_TOKEN_REGEX = re.compile(r'\b([0-9]{8,10}:[a-zA-Z0-9_-]{35})\b')
PEM_PRIVATE_KEY_REGEX = re.compile(r'-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----')


class SecretScannerService:
    """Complementary internal secret scanner to detect accidental exposure of API keys, tokens, and private keys."""

    @staticmethod
    def mask_secret(secret: str, secret_type: str) -> str:
        """Mask secrets aggressively so they cannot be reconstructed."""
        if secret_type == "openai_api_key":
            if len(secret) > 10:
                return f"sk-{'*' * (len(secret) - 7)}{secret[-4:]}"
            return "sk-***"
        elif secret_type == "telegram_bot_token":
            parts = secret.split(":")
            if len(parts) == 2:
                bot_id, token_part = parts
                masked_token = f"{'*' * (len(token_part) - 4)}{token_part[-4:]}" if len(token_part) > 4 else "***"
                return f"{bot_id}:{masked_token}"
            return "bot_token:***"
        elif secret_type == "private_key":
            return "-----BEGIN PRIVATE KEY----- ********** -----END PRIVATE KEY-----"
        else:
            if len(secret) > 8:
                return f"{secret[:3]}{'*' * (len(secret) - 7)}{secret[-4:]}"
            return "***"

    @classmethod
    async def scan(cls) -> Dict[str, Any]:
        findings = []
        scan_errors = []
        scanner_name = "Nexo Complementary SecretScannerService"

        # 1. Scan .env file
        env_file_path = Path("d:/Nexo/.env")
        if not env_file_path.exists():
            env_file_path = Path(".env")

        if env_file_path.exists():
            try:
                content = env_file_path.read_text(encoding="utf-8", errors="ignore")
                for idx, line in enumerate(content.splitlines(), 1):
                    if line.strip().startswith("#"):
                        continue
                    openai_matches = OPENAI_KEY_REGEX.findall(line)
                    for m in openai_matches:
                        findings.append({
                            "type": "openai_api_key",
                            "source": ".env",
                            "relative_path": ".env",
                            "line_number": idx,
                            "masked": cls.mask_secret(m, "openai_api_key")
                        })
                    tg_matches = TELEGRAM_TOKEN_REGEX.findall(line)
                    for m in tg_matches:
                        findings.append({
                            "type": "telegram_bot_token",
                            "source": ".env",
                            "relative_path": ".env",
                            "line_number": idx,
                            "masked": cls.mask_secret(m, "telegram_bot_token")
                        })
                    if PEM_PRIVATE_KEY_REGEX.search(line):
                        findings.append({
                            "type": "private_key",
                            "source": ".env",
                            "relative_path": ".env",
                            "line_number": idx,
                            "masked": cls.mask_secret("", "private_key")
                        })
            except Exception as e:
                logger.error(f"Error reading .env during security scan: {e}")
                scan_errors.append(f"Error reading .env: {str(e)}")

        # 2. Scan text-like files in the configured media root
        media_root = Path(settings.DEFAULT_MEDIA_ROOT)
        if not media_root.exists() or not media_root.is_dir():
            scan_errors.append(f"Configured media root '{media_root}' does not exist or is not a directory.")
        else:
            allowed_text_suffixes = {".txt", ".log", ".json", ".xml", ".ini", ".conf", ".env"}
            try:
                for root_dir, _, filenames in os.walk(media_root):
                    for filename in filenames:
                        file_path = Path(root_dir) / filename
                        if file_path.suffix.lower() not in allowed_text_suffixes:
                            continue
                        try:
                            if file_path.stat().st_size > 10 * 1024 * 1024:
                                continue
                        except Exception:
                            continue
                        try:
                            content = file_path.read_text(encoding="utf-8", errors="ignore")
                            rel_path = str(file_path.relative_to(media_root))
                            for idx, line in enumerate(content.splitlines(), 1):
                                openai_matches = OPENAI_KEY_REGEX.findall(line)
                                for m in openai_matches:
                                    findings.append({
                                        "type": "openai_api_key",
                                        "source": "media_root",
                                        "relative_path": rel_path,
                                        "line_number": idx,
                                        "masked": cls.mask_secret(m, "openai_api_key")
                                    })
                                tg_matches = TELEGRAM_TOKEN_REGEX.findall(line)
                                for m in tg_matches:
                                    findings.append({
                                        "type": "telegram_bot_token",
                                        "source": "media_root",
                                        "relative_path": rel_path,
                                        "line_number": idx,
                                        "masked": cls.mask_secret(m, "telegram_bot_token")
                                    })
                                if PEM_PRIVATE_KEY_REGEX.search(line):
                                    findings.append({
                                        "type": "private_key",
                                        "source": "media_root",
                                        "relative_path": rel_path,
                                        "line_number": idx,
                                        "masked": cls.mask_secret("", "private_key")
                                    })
                        except Exception as file_err:
                            logger.warning(f"Skipping security scan for {file_path}: {file_err}")
            except Exception as walk_err:
                logger.error(f"Error traversing media root during security scan: {walk_err}")
                scan_errors.append(f"Error traversing media root: {str(walk_err)}")

        if scan_errors:
            status = "degraded"
        elif findings:
            status = "warning"
        else:
            status = "clean"

        return {
            "status": status,
            "scanner": scanner_name,
            "findings": findings,
            "errors": scan_errors,
        }

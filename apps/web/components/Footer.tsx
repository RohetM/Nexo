import Link from "next/link";
import { Activity, Shield } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-[#1C1F2B] bg-[#070709] py-10 mt-20 text-gray-400 text-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-center justify-between gap-6">
        <div className="flex flex-col sm:flex-row items-center gap-4">
          <div className="flex items-center space-x-2">
            <div className="w-6 h-6 rounded bg-red-600 flex items-center justify-center font-bold text-xs text-white">
              N
            </div>
            <span className="font-semibold text-gray-200">Nexo</span>
          </div>
          <span className="text-xs text-gray-500">
            AI-Powered Local Media Intelligence & Library Platform
          </span>
        </div>

        <div className="flex items-center space-x-6 text-xs text-gray-400">
          <Link href="/system" className="hover:text-white flex items-center gap-1.5 transition-colors">
            <Activity className="w-3.5 h-3.5 text-red-500" />
            System Observability
          </Link>
          <span className="text-gray-700">|</span>
          <span className="flex items-center gap-1.5 text-emerald-400">
            <Shield className="w-3.5 h-3.5" />
            Safe Non-Destructive Filesystem Engine
          </span>
        </div>
      </div>
    </footer>
  );
}

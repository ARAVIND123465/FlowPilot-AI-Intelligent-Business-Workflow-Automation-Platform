import type { ReactNode } from 'react'
import { ShieldCheck } from 'lucide-react'
import { BrandLogo } from '../components/brand/BrandLogo'

interface AuthLayoutProps {
  children: ReactNode
}

const CURRENT_YEAR = new Date().getFullYear()

/**
 * Clean white enterprise authentication layout featuring dark navy typography,
 * prominent FlowPilot AI branding & tagline, and responsive centered spacing.
 */
export function AuthLayout({ children }: AuthLayoutProps) {
  return (
    <div className="min-h-screen flex flex-col justify-between bg-white text-navy-900 px-4 py-6 sm:px-8 sm:py-8">
      {/* Subtle Top Enterprise Bar */}
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between">
        <BrandLogo variant="light" size="md" showBadge />
        <div className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-navy-700">
          <ShieldCheck className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
          <span>Enterprise SSO &amp; SOC 2 Ready</span>
        </div>
      </header>

      {/* Centered Responsive Form Workspace */}
      <main className="flex flex-1 items-center justify-center py-8 sm:py-12">
        <div className="w-full max-w-[440px]">
          <div className="mb-7 text-center">
            <div className="flex justify-center">
              <BrandLogo variant="light" size="lg" showTagline />
            </div>
          </div>
          {children}
        </div>
      </main>

      {/* Clean Minimal Footer */}
      <footer className="mx-auto flex w-full max-w-6xl flex-col items-center justify-between gap-2 border-t border-slate-100 pt-5 text-xs text-slate-500 sm:flex-row">
        <span>© {CURRENT_YEAR} FlowPilot AI Inc. All rights reserved.</span>
        <span>Intelligent Business Workflow Automation Platform.</span>
      </footer>
    </div>
  )
}

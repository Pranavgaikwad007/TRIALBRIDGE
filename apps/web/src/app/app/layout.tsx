import { AppMobileNav, AppSidebar } from '@/components/layout/app-shell';
import { SiteHeader } from '@/components/layout/site-header';

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col bg-[#F7F9FE]">
      <SiteHeader />
      <AppMobileNav />
      <div className="mx-auto flex w-full max-w-[1600px] flex-1">
        <AppSidebar />
        <main id="main-content" className="min-w-0 flex-1 px-4 py-8 sm:px-6 lg:px-10">
          {children}
        </main>
      </div>
    </div>
  );
}

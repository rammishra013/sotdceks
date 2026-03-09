export default function Footer() {
  const year = new Date().getFullYear()

  return (
    <footer className="border-t border-v-grid/30 py-3 px-6 flex flex-col sm:flex-row items-center justify-center gap-1 text-[11px] text-v-muted/60">
      <span>Copyright &copy; {year} OpEx360AI Solutions. All rights reserved.</span>
      <span className="hidden sm:inline">·</span>
      <span>vsupport@opex360.ai</span>
    </footer>
  )
}

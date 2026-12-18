import { cn } from '@/lib/utils'

const assetPath = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\/+/, '')}`

// Brand badge: the NYVORA emblem (supplied identity artwork) on its dark
// tile, used in both themes. Source of truth: assets/branding/nyvora-avatar.png
// (copied to apps/desktop/public/nyvora-avatar.png for the renderer bundle).
export function BrandMark({ className, ...props }: React.ComponentProps<'span'>) {
  return (
    <span className={cn('inline-flex size-14 shrink-0 items-center justify-center', className)} {...props}>
      <img alt="" className="size-full rounded-[22%] object-cover" src={assetPath('nyvora-avatar.png')} />
    </span>
  )
}

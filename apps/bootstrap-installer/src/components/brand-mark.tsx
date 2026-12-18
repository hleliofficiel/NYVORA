import { cn } from '../lib/utils'

const assetPath = (path: string) => `${import.meta.env.BASE_URL}${path.replace(/^\/+/, '')}`

// Brand badge: the NYVORA emblem (supplied identity artwork), matching
// apps/desktop's BrandMark. Source: assets/branding/nyvora-avatar.png.
export function BrandMark({ className, ...props }: React.ComponentProps<'span'>) {
  return (
    <span className={cn('inline-flex size-14 shrink-0 items-center justify-center', className)} {...props}>
      <img alt="" className="size-full rounded-[22%] object-cover" src={assetPath('nyvora-avatar.png')} />
    </span>
  )
}

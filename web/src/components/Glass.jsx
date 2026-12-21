export default function Glass({
  as: Component = 'div',
  tier = 'glass',
  className = '',
  children,
  ...props
}) {
  const baseClass = tier === 'solid' ? 'surface-card' : 'glass'
  const merged = [baseClass, className].filter(Boolean).join(' ')
  return (
    <Component className={merged} {...props}>
      {children}
    </Component>
  )
}

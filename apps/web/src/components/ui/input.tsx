import * as React from 'react';

import { cn } from '@/lib/utils';

export type InputProps = React.InputHTMLAttributes<HTMLInputElement>;

const Input = React.forwardRef<HTMLInputElement, InputProps>(({ className, type, ...props }, ref) => (
  <input
    type={type}
    ref={ref}
    className={cn(
      'flex h-10 w-full rounded-xl border border-input bg-white px-3.5 py-2 text-sm text-foreground shadow-[0_1px_2px_rgb(10_19_40_/_0.03)] transition-colors',
      'placeholder:text-muted-foreground/80',
      'focus-visible:border-royal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/25 focus-visible:ring-offset-0',
      'disabled:cursor-not-allowed disabled:opacity-50',
      'aria-[invalid=true]:border-destructive aria-[invalid=true]:focus-visible:ring-destructive/25',
      className,
    )}
    {...props}
  />
));
Input.displayName = 'Input';

export { Input };

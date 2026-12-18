import { clsx } from 'clsx';

export function Card({ children, className, ...props }) {
  return (
    <div className={clsx('card', className)} {...props}>
      {children}
    </div>
  );
}

export function CardHeader({ children, className, ...props }) {
  return <div className={clsx('card-header', className)} {...props}>{children}</div>;
}

export function CardBody({ children, className, ...props }) {
  return <div className={clsx('card-body', className)} {...props}>{children}</div>;
}

export function CardFooter({ children, className, ...props }) {
  return <div className={clsx('card-footer', className)} {...props}>{children}</div>;
}
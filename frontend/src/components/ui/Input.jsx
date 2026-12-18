import { clsx } from 'clsx';

export function Input({ label, error, helperText, className, id, ...props }) {
  const inputId = id || label?.toLowerCase().replace(/\s+/g, '-');
  return (
    <div className="w-full">
      {label && <label htmlFor={inputId} className="label">{label}</label>}
      <input
        id={inputId}
        className={clsx('input', error && 'border-danger focus:ring-danger/20 focus:border-danger', className)}
        aria-invalid={!!error}
        aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
        {...props}
      />
      {error && <p id={`${inputId}-error`} className="mt-1.5 text-sm text-danger" role="alert">{error}</p>}
      {helperText && !error && <p id={`${inputId}-helper`} className="mt-1.5 text-sm text-muted">{helperText}</p>}
    </div>
  );
}

export function Textarea({ label, error, helperText, className, id, ...props }) {
  const inputId = id || label?.toLowerCase().replace(/\s+/g, '-');
  return (
    <div className="w-full">
      {label && <label htmlFor={inputId} className="label">{label}</label>}
      <textarea
        id={inputId}
        className={clsx('input min-h-[100px] resize-y', error && 'border-danger focus:ring-danger/20 focus:border-danger', className)}
        aria-invalid={!!error}
        aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
        {...props}
      />
      {error && <p id={`${inputId}-error`} className="mt-1.5 text-sm text-danger" role="alert">{error}</p>}
      {helperText && !error && <p id={`${inputId}-helper`} className="mt-1.5 text-sm text-muted">{helperText}</p>}
    </div>
  );
}

export function Select({ label, error, helperText, options, className, id, ...props }) {
  const inputId = id || label?.toLowerCase().replace(/\s+/g, '-');
  return (
    <div className="w-full">
      {label && <label htmlFor={inputId} className="label">{label}</label>}
      <select
        id={inputId}
        className={clsx('select', error && 'border-danger focus:ring-danger/20 focus:border-danger', className)}
        aria-invalid={!!error}
        aria-describedby={error ? `${inputId}-error` : helperText ? `${inputId}-helper` : undefined}
        {...props}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {opt.label}
          </option>
        ))}
      </select>
      {error && <p id={`${inputId}-error`} className="mt-1.5 text-sm text-danger" role="alert">{error}</p>}
      {helperText && !error && <p id={`${inputId}-helper`} className="mt-1.5 text-sm text-muted">{helperText}</p>}
    </div>
  );
}
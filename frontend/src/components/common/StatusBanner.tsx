interface StatusBannerProps {
  variant: 'info' | 'warning' | 'error' | 'success';
  title?: string;
  message: string;
  actionLabel?: string;
  onAction?: () => void;
}

export function StatusBanner({
  variant,
  title,
  message,
  actionLabel,
  onAction,
}: StatusBannerProps) {
  return (
    <div className={`ww-alert ww-alert-${variant}`} role={variant === 'error' ? 'alert' : 'status'}>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '0.75rem',
        }}
      >
        <div>
          {title ? <strong style={{ marginRight: '0.4rem' }}>{title}:</strong> : null}
          <span>{message}</span>
        </div>
        {actionLabel && onAction ? (
          <button type="button" className="ww-btn ww-btn-secondary ww-btn-sm" onClick={onAction}>
            {actionLabel}
          </button>
        ) : null}
      </div>
    </div>
  );
}

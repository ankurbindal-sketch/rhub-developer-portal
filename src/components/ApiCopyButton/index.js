import React, {useCallback, useEffect, useRef, useState} from 'react';
import clsx from 'clsx';

/**
 * Copy-to-clipboard control.
 *
 * The Clipboard API is unavailable on insecure origins and throws when the
 * document is not focused, so every call is guarded and failure is reported in
 * the label rather than thrown.
 */
export default function ApiCopyButton({text, label = 'Copy', className}) {
  const [state, setState] = useState('idle');
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const copy = useCallback(async () => {
    clearTimeout(timer.current);
    try {
      await navigator.clipboard.writeText(text);
      setState('copied');
    } catch (err) {
      setState('failed');
    }
    timer.current = setTimeout(() => setState('idle'), 2000);
  }, [text]);

  return (
    <button
      type="button"
      className={clsx('rhub-copy', state !== 'idle' && 'rhub-copy--active', className)}
      onClick={copy}
      aria-label={label}>
      {state === 'copied' ? 'Copied' : state === 'failed' ? 'Press Ctrl+C' : label}
    </button>
  );
}

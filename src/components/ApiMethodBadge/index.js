import React from 'react';
import clsx from 'clsx';

/**
 * Coloured HTTP method badge.
 *
 * The RHUB corpus contains GET, POST and PUT only. DELETE and PATCH are styled
 * so the component stays correct if the source ever documents them, but no RHUB
 * page uses them today and none is ever inferred: the method comes from the
 * page's own endpoint block, which rhubconv built from the RHUB source.
 */
export default function ApiMethodBadge({method, className, size}) {
  if (!method) {
    return null;
  }
  const value = String(method).toUpperCase();
  return (
    <span
      className={clsx(
        'rhub-method',
        `rhub-method--${value.toLowerCase()}`,
        size === 'sm' && 'rhub-method--sm',
        className,
      )}>
      {value}
    </span>
  );
}

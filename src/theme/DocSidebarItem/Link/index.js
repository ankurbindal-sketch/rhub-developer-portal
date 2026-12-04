import React from 'react';
import clsx from 'clsx';
import {ThemeClassNames} from '@docusaurus/theme-common';
import {isActiveSidebarItem} from '@docusaurus/plugin-content-docs/client';
import Link from '@docusaurus/Link';
import isInternalUrl from '@docusaurus/isInternalUrl';
import IconExternalLink from '@theme/Icon/ExternalLink';
import ApiMethodBadge from '@site/src/components/ApiMethodBadge';
import apiMethods from '@site/src/data/apiMethods.json';
import styles from './styles.module.css';

/**
 * Swizzled from @docusaurus/theme-classic DocSidebarItem/Link.
 *
 * The only change is the HTTP method badge. The method is looked up by doc id
 * in src/data/apiMethods.json, which tools/generate.py writes from the pages'
 * own endpoint blocks. A page without a documented endpoint gets no badge, so
 * guides and index pages are untouched.
 */
function LinkLabel({label}) {
  return <span className={styles.linkLabel}>{label}</span>;
}

export default function DocSidebarItemLink({
  item,
  onItemClick,
  activePath,
  level,
  index,
  ...props
}) {
  const {href, label, className, autoAddBaseUrl} = item;
  const isActive = isActiveSidebarItem(item, activePath);
  const isInternalLink = isInternalUrl(href);
  const method = item.docId ? apiMethods[item.docId] : undefined;

  return (
    <li
      className={clsx(
        ThemeClassNames.docs.docSidebarItemLink,
        ThemeClassNames.docs.docSidebarItemLinkLevel(level),
        'menu__list-item',
        className,
      )}
      key={label}>
      <Link
        className={clsx(
          'menu__link',
          !isInternalLink && styles.menuExternalLink,
          method && 'rhub-menu__link--api',
          {
            'menu__link--active': isActive,
          },
        )}
        autoAddBaseUrl={autoAddBaseUrl}
        aria-current={isActive ? 'page' : undefined}
        to={href}
        {...(isInternalLink && {
          onClick: onItemClick ? () => onItemClick(item) : undefined,
        })}
        {...props}>
        {method && <ApiMethodBadge method={method} size="sm" className="rhub-menu__badge" />}
        <LinkLabel label={label} />
        {!isInternalLink && <IconExternalLink />}
      </Link>
    </li>
  );
}

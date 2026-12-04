import React from 'react';
import clsx from 'clsx';
import {useWindowSize} from '@docusaurus/theme-common';
import {useDoc} from '@docusaurus/plugin-content-docs/client';
import DocItemPaginator from '@theme/DocItem/Paginator';
import DocVersionBanner from '@theme/DocVersionBanner';
import DocVersionBadge from '@theme/DocVersionBadge';
import DocItemFooter from '@theme/DocItem/Footer';
import DocItemTOCMobile from '@theme/DocItem/TOC/Mobile';
import DocItemTOCDesktop from '@theme/DocItem/TOC/Desktop';
import DocItemContent from '@theme/DocItem/Content';
import DocBreadcrumbs from '@theme/DocBreadcrumbs';
import ContentVisibility from '@theme/ContentVisibility';
import ApiCodePanel from '@site/src/components/ApiCodePanel';
import styles from './styles.module.css';

/**
 * Swizzled from @docusaurus/theme-classic DocItem/Layout.
 *
 * The only change is the right-hand column. Three cases, decided by the page's
 * own frontmatter, which tools/generate.py derives from the endpoint block:
 *
 *   api_kind: reference, not api_wide -> code panel in the right column
 *   api_kind: reference, api_wide     -> no right column; the content keeps the
 *                                        full width, because the validation
 *                                        matrices and field tables on those
 *                                        pages do not survive a narrower one
 *   anything else (guides)            -> unchanged: table of contents
 *
 * The mobile table of contents is left in place for every page, so a reference
 * page is still navigable on a phone where the panel moves below the content.
 */
function useDocTOC() {
  const {frontMatter, toc} = useDoc();
  const windowSize = useWindowSize();
  const hidden = frontMatter.hide_table_of_contents;
  const canRender = !hidden && toc.length > 0;
  const mobile = canRender ? <DocItemTOCMobile /> : undefined;
  const desktop =
    canRender && (windowSize === 'desktop' || windowSize === 'ssr') ? (
      <DocItemTOCDesktop />
    ) : undefined;
  return {hidden, mobile, desktop};
}

export default function DocItemLayout({children}) {
  const docTOC = useDocTOC();
  const {metadata, frontMatter} = useDoc();

  const isReference = frontMatter.api_kind === 'reference';
  const isWide = frontMatter.api_wide === true;
  const showPanel = isReference && !isWide && Boolean(frontMatter.api_method);
  const showTOC = !showPanel && Boolean(docTOC.desktop);
  const hasRightColumn = showPanel || showTOC;

  return (
    <div className={clsx('row', isReference && 'rhub-doc--reference')}>
      <div className={clsx('col', hasRightColumn && styles.docItemCol)}>
        <ContentVisibility metadata={metadata} />
        <DocVersionBanner />
        <div className={styles.docItemContainer}>
          <article>
            <DocBreadcrumbs />
            <DocVersionBadge />
            {docTOC.mobile}
            <DocItemContent>{children}</DocItemContent>
            <DocItemFooter />
          </article>
          <DocItemPaginator />
        </div>
      </div>
      {hasRightColumn && (
        <div className="col col--3 rhub-doc__aside">
          {showPanel ? <ApiCodePanel frontMatter={frontMatter} /> : docTOC.desktop}
        </div>
      )}
    </div>
  );
}

import React, {useMemo, useState} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import ApiMethodBadge from '@site/src/components/ApiMethodBadge';
import ApiCopyButton from '@site/src/components/ApiCopyButton';

/**
 * Right-hand reference panel: endpoint, environment switch and a cURL example.
 *
 * ACCURACY NOTE — nothing here is invented.
 *
 *  - method, path and both base URLs come from the page's own frontmatter,
 *    which tools/generate.py derives from the endpoint block rhubconv built
 *    from the RHUB source.
 *  - the two headers are the convention documented once on the Authentication
 *    page ("Send the token on subsequent API calls in the Authorization
 *    header", plus the documented Content-Type). They are not per-endpoint
 *    header tables, and the panel says so by linking to Authentication.
 *  - the request body is NOT reproduced here. Where a method carries a body,
 *    the cURL shows a clearly marked placeholder pointing at the page's own
 *    request example rather than a fabricated payload.
 *  - the token is always the placeholder YOUR_ACCESS_TOKEN. No real
 *    credential is ever emitted.
 */

const CONTENT_TYPE = 'application/json; charset=utf-8';
const BODY_METHODS = new Set(['POST', 'PUT', 'PATCH']);

function isTokenEndpoint(path) {
  // The token request cannot carry a bearer token, and the Authentication page
  // documents its body as form data rather than JSON.
  return typeof path === 'string' && path.includes('/oauth/token');
}

function buildCurl({method, url, path}) {
  const verb = String(method || 'GET').toUpperCase();
  const lines = [`curl -X ${verb} \\`, `  '${url}' \\`];
  if (isTokenEndpoint(path)) {
    lines.push(`  -H 'Content-Type: application/x-www-form-urlencoded' \\`);
    lines.push(`  -d 'grant_type=password&username=YOUR_USERNAME&password=YOUR_PASSWORD'`);
    return lines.join('\n');
  }
  lines.push(`  -H 'Authorization: Bearer YOUR_ACCESS_TOKEN' \\`);
  if (BODY_METHODS.has(verb)) {
    lines.push(`  -H 'Content-Type: ${CONTENT_TYPE}' \\`);
    lines.push(`  -d '<request body — see the request example on this page>'`);
  } else {
    lines.push(`  -H 'Content-Type: ${CONTENT_TYPE}'`);
  }
  return lines.join('\n');
}

export default function ApiCodePanel({frontMatter}) {
  const environments = useMemo(() => {
    const found = [];
    if (frontMatter.api_env_sandbox) {
      found.push({name: 'Sandbox', url: frontMatter.api_env_sandbox});
    }
    if (frontMatter.api_env_production) {
      found.push({name: 'Production', url: frontMatter.api_env_production});
    }
    return found;
  }, [frontMatter]);

  const [active, setActive] = useState(0);

  if (!frontMatter.api_method || !frontMatter.api_path) {
    return null;
  }

  const current = environments[active] || environments[0];
  const curl = current
    ? buildCurl({
        method: frontMatter.api_method,
        url: current.url,
        path: frontMatter.api_path,
      })
    : null;

  return (
    <aside className="rhub-panel" aria-label="Endpoint reference">
      <div className="rhub-panel__block rhub-panel__block--endpoint">
        <div className="rhub-panel__heading">Endpoint</div>
        <div className="rhub-panel__endpoint">
          <ApiMethodBadge method={frontMatter.api_method} size="sm" />
          <code className="rhub-panel__path">{frontMatter.api_path}</code>
        </div>
        <ApiCopyButton
          text={frontMatter.api_path}
          label="Copy path"
          className="rhub-panel__copy"
        />
      </div>

      {environments.length > 0 && (
        <div className="rhub-panel__block rhub-panel__block--baseurl">
          <div className="rhub-panel__heading">Base URL</div>
          <div className="rhub-panel__tabs" role="tablist">
            {environments.map((env, i) => (
              <button
                key={env.name}
                type="button"
                role="tab"
                aria-selected={i === active}
                className={clsx(
                  'rhub-panel__tab',
                  i === active && 'rhub-panel__tab--active',
                )}
                onClick={() => setActive(i)}>
                {env.name}
              </button>
            ))}
          </div>
          <code className="rhub-panel__url">{current.url}</code>
        </div>
      )}

      {curl && (
        <div className="rhub-panel__block">
          <div className="rhub-panel__heading">
            <span>cURL</span>
            <ApiCopyButton text={curl} />
          </div>
          <pre className="rhub-panel__code">
            <code>{curl}</code>
          </pre>
          {isTokenEndpoint(frontMatter.api_path) ? (
            <p className="rhub-panel__note">
              Replace <code>YOUR_USERNAME</code> and <code>YOUR_PASSWORD</code> with the
              credentials supplied during onboarding. The token returned here is what every
              other endpoint sends in its <code>Authorization</code> header.
            </p>
          ) : (
            <p className="rhub-panel__note">
              Headers follow the convention documented under{' '}
              <Link to="/docs/authentication/authentication">Authentication</Link>. Replace{' '}
              <code>YOUR_ACCESS_TOKEN</code> with the token returned by the token request.
            </p>
          )}
        </div>
      )}
    </aside>
  );
}

import { SITE_URL } from '#lib/seo/site.ts';

export const prerender = true;

export function GET() {
    const body = `# allow crawling everything by default
User-agent: *
Allow: /

Sitemap: ${SITE_URL}/sitemap.xml
`;

    return new Response(body, {
        headers: { 'Content-Type': 'text/plain' }
    });
}

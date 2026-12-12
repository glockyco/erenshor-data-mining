import { defineEnvVars } from '@sveltejs/kit/env';

export const variables = defineEnvVars({
    PUBLIC_CLOUDFLARE_ANALYTICS_TOKEN: {
        description: 'Cloudflare Web Analytics token. Leave empty to turn analytics off.',
        public: true,
        static: true,
        schema: (value: string | undefined) => value ?? ''
    }
});

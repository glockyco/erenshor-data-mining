<script lang="ts">
    import { beforeNavigate } from '$app/navigation';
    import '@fontsource/hanken-grotesk/400.css';
    import '@fontsource/hanken-grotesk/500.css';
    import '@fontsource/hanken-grotesk/600.css';
    import '@fontsource/hanken-grotesk/700.css';
    import '@fontsource/hanken-grotesk/800.css';
    import '@fontsource/jetbrains-mono/400.css';
    import '@fontsource/jetbrains-mono/500.css';
    import '../app.css';

    beforeNavigate(async () => {
        if (!('serviceWorker' in navigator)) return;
        const registration = await navigator.serviceWorker.ready;
        if (registration.waiting) {
            registration.waiting.postMessage({ type: 'SKIP_WAITING' });
        }
    });
</script>

<slot />

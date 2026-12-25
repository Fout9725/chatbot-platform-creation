import {defineConfig} from "vite";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import {componentTagger} from "pp-tagger";

// https://vitejs.dev/config/
const hmrKeepalive = {
    name: 'hmr-ws-keepalive',
    configureServer(server: any) {
        let timer: ReturnType<typeof setTimeout> | null = null;
        const tick = () => {
            server.ws?.send({type: 'ping'});
            timer = setTimeout(tick, 5000 + Math.floor(Math.random() * 4000));
        };
        timer = setTimeout(tick, 5000 + Math.floor(Math.random() * 4000));
        server.httpServer?.on('close', () => {
            if (timer) clearTimeout(timer);
        });
    },
};

export default defineConfig(({mode}) => ({
    plugins: [
        hmrKeepalive,
        react(),
        mode === 'development' &&
        componentTagger(),
    ].filter(Boolean),
    resolve: {
        alias: {
            "@": path.resolve(__dirname, "./src"),
        },
    },
    build: {
        rollupOptions: {
            output: {
                manualChunks(id) {
                    if (id.includes('node_modules/react-dom')) return 'vendor-react';
                    if (id.includes('node_modules/react-router')) return 'vendor-router';
                    if (id.includes('node_modules/recharts')) return 'vendor-charts';
                    if (id.includes('node_modules/framer-motion')) return 'vendor-anim';
                    if (id.includes('node_modules/lucide-react')) return 'vendor-icons';
                    if (id.includes('node_modules/xlsx')) return 'vendor-xlsx';
                    if (id.includes('node_modules/pdfjs-dist')) return 'vendor-pdf';
                    if (id.includes('node_modules')) return 'vendor';
                },
            },
        },
    },
    server: {
        host: '0.0.0.0',
        port: 5173,
        allowedHosts: true,
        hmr: {
            timeout: 7000,
            overlay: false
        }
    },
}));

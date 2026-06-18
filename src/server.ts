import { createServer } from 'http';
import { parse } from 'url';
import next from 'next';

const dev = process.env.COZE_PROJECT_ENV !== 'PROD';
const hostname = process.env.HOSTNAME || 'localhost';
const port = parseInt(process.env.PORT || '5000', 10);
const apiPort = process.env.API_PORT || '8000';

// Create Next.js app
const app = next({ dev, hostname, port });
const handle = app.getRequestHandler();

app.prepare().then(() => {
  const server = createServer(async (req, res) => {
    try {
      const parsedUrl = parse(req.url!, true);

      // Proxy /api/* requests to FastAPI backend
      if (parsedUrl.pathname?.startsWith('/api/')) {
        const targetUrl = `http://127.0.0.1:${apiPort}${parsedUrl.pathname}${parsedUrl.search ? '?' + parsedUrl.search : ''}`;

        const proxyReq = await import('http').then(http =>
          new Promise<void>((resolve, reject) => {
            const proxy = http.request(
              targetUrl,
              {
                method: req.method,
                headers: { ...req.headers, host: `127.0.0.1:${apiPort}` },
              },
              (proxyRes) => {
                res.writeHead(proxyRes.statusCode || 500, proxyRes.headers);
                proxyRes.pipe(res, { end: true });
                resolve();
              }
            );
            proxy.on('error', (err) => {
              console.error('Proxy error:', err.message);
              res.writeHead(502, { 'Content-Type': 'application/json' });
              res.end(JSON.stringify({ success: false, error: 'Backend unavailable' }));
              resolve();
            });
            if (req.method !== 'GET' && req.method !== 'HEAD') {
              req.pipe(proxy, { end: true });
            } else {
              proxy.end();
            }
          })
        );
        return;
      }

      await handle(req, res, parsedUrl);
    } catch (err) {
      console.error('Error occurred handling', req.url, err);
      res.statusCode = 500;
      res.end('Internal server error');
    }
  });
  server.once('error', err => {
    console.error(err);
    process.exit(1);
  });
  server.listen(port, () => {
    console.log(
      `> Server listening at http://${hostname}:${port} as ${
        dev ? 'development' : process.env.COZE_PROJECT_ENV
      } (API proxy → :${apiPort})`,
    );
  });
});

// Load test: run with  k6 run k6/load.js   (BASE_URL defaults to the kind NodePort)
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '30s', target: 20 },
    { duration: '1m', target: 100 },
    { duration: '30s', target: 0 },
  ],
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<500'] },
};

const BASE = __ENV.BASE_URL || 'http://localhost:18080';

export default function () {
  const payload = JSON.stringify({
    service: 'load-test', sha: 'k6', status: Math.random() < 0.1 ? 'failed' : 'success',
    commit_at: '2020-01-01T00:00:00Z',
  });
  const post = http.post(`${BASE}/deployments`, payload, { headers: { 'Content-Type': 'application/json' } });
  check(post, { 'created': (r) => r.status === 201 });
  check(http.get(`${BASE}/dora?service=load-test`), { 'dora ok': (r) => r.status === 200 });
  sleep(0.2);
}

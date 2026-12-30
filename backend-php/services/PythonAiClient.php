<?php
declare(strict_types=1);

final class PythonAiClient
{
    private string $baseUrl;
    private string $apiKey;
    private int $timeout;

    public function __construct(array $cfg)
    {
        $ai = $cfg['python_ai'];
        $this->baseUrl = rtrim($ai['url'], '/');
        $this->apiKey = $ai['key'];
        $this->timeout = (int)($ai['timeout'] ?? 45);
    }

    public function get(string $path): array
    {
        return $this->request('GET', $path, null);
    }

    public function post(string $path, array $payload): array
    {
        return $this->request('POST', $path, $payload);
    }

    private function request(string $method, string $path, ?array $payload): array
    {
        $url = $this->baseUrl . $path;
        $ch = curl_init($url);
        $headers = [
            'Accept: application/json',
            'X-Saarthi-Key: ' . $this->apiKey,
        ];
        curl_setopt($ch, CURLOPT_RETURNTRANSFER, true);
        curl_setopt($ch, CURLOPT_TIMEOUT, $this->timeout);
        curl_setopt($ch, CURLOPT_CONNECTTIMEOUT, 5);

        if ($method === 'POST') {
            $body = json_encode($payload ?? [], JSON_UNESCAPED_UNICODE);
            $headers[] = 'Content-Type: application/json';
            curl_setopt($ch, CURLOPT_POST, true);
            curl_setopt($ch, CURLOPT_POSTFIELDS, $body);
        }
        curl_setopt($ch, CURLOPT_HTTPHEADER, $headers);

        $raw = curl_exec($ch);
        $err = curl_error($ch);
        $code = (int)curl_getinfo($ch, CURLINFO_HTTP_CODE);
        curl_close($ch);

        if ($raw === false || $err !== '') {
            return [
                'ok' => false,
                'status' => 503,
                'error' => 'Python AI service unreachable at ' . $this->baseUrl . ' (' . $err . '). Start python-ai FastAPI service.',
            ];
        }

        $decoded = json_decode($raw, true);
        if (!is_array($decoded)) {
            return [
                'ok' => false,
                'status' => $code ?: 502,
                'error' => 'Invalid JSON response from Python AI service.',
            ];
        }
        if ($code >= 400) {
            return [
                'ok' => false,
                'status' => $code,
                'error' => $decoded['detail'] ?? 'Python AI service error.',
                'data' => $decoded,
            ];
        }
        return ['ok' => true, 'status' => $code, 'data' => $decoded];
    }
}

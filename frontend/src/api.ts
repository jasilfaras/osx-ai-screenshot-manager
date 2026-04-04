/**
 * API Client for Screenshot Search Backend
 * Communicates with FastAPI at http://127.0.0.1:8000
 */

const API_BASE = 'http://127.0.0.1:8000';

export interface SearchResult {
  id: string;
  path: string;
  description: string;
  distance: number;
}

export interface SearchResponse {
  success: boolean;
  count: number;
  results: SearchResult[];
  error?: string;
}

export interface HealthResponse {
  status: 'healthy' | 'degraded' | 'error';
  ollama_reachable: boolean;
  document_count: number;
  error?: string;
}

export async function search(query: string, limit: number = 3): Promise<SearchResponse> {
  try {
    const response = await fetch(`${API_BASE}/search`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ query, limit }),
    });

    if (!response.ok) {
      throw new Error(`API error: ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    return {
      success: false,
      count: 0,
      results: [],
      error: error instanceof Error ? error.message : 'Unknown error',
    };
  }
}

export async function getHealth(): Promise<HealthResponse> {
  try {
    const response = await fetch(`${API_BASE}/health`);

    if (!response.ok) {
      throw new Error(`Health check failed: ${response.status}`);
    }

    return await response.json();
  } catch (error) {
    return {
      status: 'error',
      ollama_reachable: false,
      document_count: 0,
      error: error instanceof Error ? error.message : 'Unknown error',
    };
  }
}

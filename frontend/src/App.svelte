<script>
  import { onMount } from 'svelte';

  const API_BASE = 'http://localhost:8000';
  const DEBOUNCE_MS = 320;

  let query = '';
  let results = [];
  let loading = false;
  let error = '';
  let connectionState = 'connecting';
  let documentCount = 0;
  let debounceTimer = null;
  let requestToken = 0;

  function getFilename(path) {
    const clean = path.replaceAll('\\\\', '/');
    return clean.split('/').pop() ?? path;
  }

  function fileToSrc(path) {
    return encodeURI(`file://${path}`);
  }

  async function checkHealth() {
    try {
      const res = await fetch(`${API_BASE}/health`);
      if (!res.ok) {
        connectionState = 'offline';
        return;
      }
      const payload = await res.json();
      connectionState = payload.status === 'healthy' ? 'online' : 'offline';
      documentCount = payload.document_count ?? 0;
    } catch (_err) {
      connectionState = 'offline';
    }
  }

  async function performSearch(text) {
    const trimmed = text.trim();
    if (!trimmed) {
      results = [];
      error = '';
      loading = false;
      return;
    }

    const token = ++requestToken;
    loading = true;
    error = '';

    try {
      const response = await fetch(`${API_BASE}/search`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ query: trimmed, limit: 24 }),
      });

      if (!response.ok) {
        const detail = await response.text();
        throw new Error(detail || `Search failed with status ${response.status}`);
      }

      const payload = await response.json();
      if (token !== requestToken) {
        return;
      }

      if (!payload.success) {
        throw new Error(payload.error || 'Search failed');
      }

      results = payload.results || [];
      connectionState = 'online';
    } catch (err) {
      if (token !== requestToken) {
        return;
      }
      results = [];
      error = err instanceof Error ? err.message : 'Search request failed';
      connectionState = 'offline';
    } finally {
      if (token === requestToken) {
        loading = false;
      }
    }
  }

  function queueSearch() {
    if (debounceTimer) {
      clearTimeout(debounceTimer);
    }
    debounceTimer = setTimeout(() => {
      performSearch(query);
    }, DEBOUNCE_MS);
  }

  function onInput() {
    queueSearch();
  }

  function onKeydown(event) {
    if (event.key === 'Enter') {
      if (debounceTimer) {
        clearTimeout(debounceTimer);
      }
      performSearch(query);
    }
  }

  async function quickOpen(path) {
    try {
      window.open(fileToSrc(path), '_blank', 'noopener,noreferrer');
    } catch (err) {
      error = err instanceof Error
        ? `Unable to open file: ${err.message}`
        : 'Unable to open file';
    }
  }

  onMount(() => {
    checkHealth();
    const interval = setInterval(checkHealth, 15000);
    return () => {
      clearInterval(interval);
      if (debounceTimer) {
        clearTimeout(debounceTimer);
      }
    };
  });
</script>

<main class="app-shell">
  <section class="hero">
    <div class="brand">
      <h1>Screenshot Manager</h1>
      <p>Search your macOS screenshots instantly</p>
    </div>

    <div class="connection-pill {connectionState}">
      <span class="dot"></span>
      <span>
        {#if connectionState === 'online'}
          Backend Online • {documentCount} indexed
        {:else if connectionState === 'connecting'}
          Connecting...
        {:else}
          Backend Offline
        {/if}
      </span>
    </div>
  </section>

  <section class="search-wrap">
    <input
      class="search-input"
      type="text"
      placeholder="Search screenshots..."
      bind:value={query}
      on:input={onInput}
      on:keydown={onKeydown}
      autocomplete="off"
      spellcheck="false"
    />
  </section>

  {#if error}
    <div class="error-banner">{error}</div>
  {/if}

  <section class="grid-wrap">
    {#if loading}
      <div class="empty-state">Searching...</div>
    {:else if query.trim() && results.length === 0}
      <div class="empty-state">No matches for "{query}"</div>
    {:else if !query.trim()}
      <div class="empty-state">Type to search across indexed screenshots</div>
    {:else}
      <div class="gallery-grid">
        {#each results as item}
          <button class="image-card" type="button" on:click={() => quickOpen(item.path)}>
            <img
              src={fileToSrc(item.path)}
              alt={getFilename(item.path)}
              loading="lazy"
            />

            <div class="overlay">
              <div class="filename" title={item.path}>{getFilename(item.path)}</div>
              <div class="distance">Distance {item.distance?.toFixed(2) ?? 'N/A'}</div>
            </div>
          </button>
        {/each}
      </div>
    {/if}
  </section>
</main>

<style>
  :global(html, body) {
    margin: 0;
    min-height: 100%;
    background: #1c1c1e;
    color: #ffffff;
    font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', sans-serif;
  }

  :global(*) {
    box-sizing: border-box;
  }

  .app-shell {
    min-height: 100vh;
    background:
      radial-gradient(1200px 600px at 20% -10%, rgba(57, 86, 122, 0.25), transparent 60%),
      radial-gradient(900px 500px at 110% 10%, rgba(80, 95, 120, 0.18), transparent 55%),
      #1c1c1e;
    padding: 28px;
  }

  .hero {
    max-width: 1200px;
    margin: 0 auto 20px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
  }

  .brand h1 {
    margin: 0;
    font-size: clamp(1.5rem, 2vw, 2.1rem);
    font-weight: 640;
    letter-spacing: 0.01em;
  }

  .brand p {
    margin: 6px 0 0;
    color: rgba(255, 255, 255, 0.66);
    font-size: 0.95rem;
  }

  .connection-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    border-radius: 999px;
    padding: 7px 12px;
    font-size: 0.82rem;
    backdrop-filter: blur(16px);
    background: rgba(255, 255, 255, 0.06);
    border: 1px solid rgba(255, 255, 255, 0.12);
  }

  .connection-pill .dot {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: #909090;
  }

  .connection-pill.online .dot {
    background: #31d158;
    box-shadow: 0 0 0 4px rgba(49, 209, 88, 0.15);
  }

  .connection-pill.offline .dot {
    background: #ff453a;
    box-shadow: 0 0 0 4px rgba(255, 69, 58, 0.12);
  }

  .search-wrap {
    max-width: 1200px;
    margin: 0 auto 18px;
  }

  .search-input {
    width: 100%;
    border: none;
    outline: none;
    border-radius: 20px;
    background: rgba(255, 255, 255, 0.08);
    color: #ffffff;
    font-size: clamp(1.1rem, 2vw, 1.4rem);
    font-weight: 500;
    padding: 18px 22px;
    transition: transform 180ms ease, box-shadow 180ms ease, background 180ms ease;
    backdrop-filter: blur(20px);
  }

  .search-input::placeholder {
    color: rgba(255, 255, 255, 0.42);
  }

  .search-input:focus {
    transform: translateY(-1px);
    background: rgba(255, 255, 255, 0.11);
    box-shadow:
      0 0 0 1px rgba(255, 255, 255, 0.28),
      0 12px 30px rgba(43, 74, 112, 0.35),
      inset 0 0 20px rgba(255, 255, 255, 0.06);
  }

  .error-banner {
    max-width: 1200px;
    margin: 0 auto 14px;
    border-radius: 12px;
    background: rgba(255, 69, 58, 0.16);
    border: 1px solid rgba(255, 69, 58, 0.35);
    color: #ffd4d1;
    padding: 10px 12px;
    font-size: 0.9rem;
  }

  .grid-wrap {
    max-width: 1200px;
    margin: 0 auto;
  }

  .empty-state {
    text-align: center;
    color: rgba(255, 255, 255, 0.6);
    padding: 34px 10px;
    font-size: 0.95rem;
  }

  .gallery-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
    gap: 16px;
  }

  .image-card {
    position: relative;
    border: none;
    padding: 0;
    margin: 0;
    height: 176px;
    border-radius: 14px;
    overflow: hidden;
    cursor: pointer;
    text-align: left;
    background: rgba(255, 255, 255, 0.06);
    transition: transform 180ms ease, box-shadow 180ms ease;
  }

  .image-card img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    transition: transform 220ms ease, filter 220ms ease;
  }

  .overlay {
    position: absolute;
    inset: auto 0 0 0;
    padding: 12px 12px 10px;
    background: linear-gradient(to top, rgba(0, 0, 0, 0.72), rgba(0, 0, 0, 0));
    color: #ffffff;
    opacity: 0;
    transform: translateY(8px);
    transition: opacity 220ms ease, transform 220ms ease;
  }

  .filename {
    font-size: 0.83rem;
    font-weight: 560;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .distance {
    margin-top: 5px;
    font-size: 0.76rem;
    color: rgba(255, 255, 255, 0.75);
  }

  .image-card:hover,
  .image-card:focus-visible {
    transform: translateY(-3px) scale(1.01);
    box-shadow: 0 20px 38px rgba(0, 0, 0, 0.38);
  }

  .image-card:hover img,
  .image-card:focus-visible img {
    transform: scale(1.06);
    filter: brightness(0.72);
  }

  .image-card:hover .overlay,
  .image-card:focus-visible .overlay {
    opacity: 1;
    transform: translateY(0);
  }

  @media (max-width: 680px) {
    .app-shell {
      padding: 18px;
    }

    .gallery-grid {
      grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
      gap: 12px;
    }

    .image-card {
      height: 142px;
    }
  }
</style>

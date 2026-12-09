import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Mock MapLibre GL JS in jsdom tests (WebGL canvas unavailable in jsdom)
vi.mock('maplibre-gl', () => {
  class MockMarker {
    private el: HTMLElement;
    constructor(opts?: { element?: HTMLElement }) {
      this.el = opts?.element || document.createElement('div');
    }
    setLngLat() {
      return this;
    }
    addTo() {
      return this;
    }
    remove() {}
    getElement() {
      return this.el;
    }
  }
  class MockMap {
    on(event: string, cb: () => void) {
      if (event === 'load') setTimeout(cb, 0);
    }
    addControl() {}
    addSource() {}
    addLayer() {}
    getSource() {
      return { setData: () => {} };
    }
    remove() {}
  }
  class MockLngLatBounds {
    extend() {
      return this;
    }
  }
  class MockNavigationControl {}
  return {
    default: {
      Map: MockMap,
      Marker: MockMarker,
      NavigationControl: MockNavigationControl,
      LngLatBounds: MockLngLatBounds,
    },
    Map: MockMap,
    Marker: MockMarker,
    NavigationControl: MockNavigationControl,
    LngLatBounds: MockLngLatBounds,
  };
});

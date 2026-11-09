/**
 * reveal.ts — Svelte action for PowerPoint-style viewport entrance animations.
 * Triggers majestic, slower fly-in animation when the target enters the viewport.
 */
export function reveal(node: HTMLElement, options: { delay?: number; threshold?: number } = {}) {
  const { delay = 0, threshold = 0.15 } = options;

  if (typeof window === 'undefined' || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    node.classList.remove('reveal-hidden');
    return;
  }

  node.classList.add('reveal-hidden');

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          if (delay > 0) {
            node.style.animationDelay = `${delay}ms`;
          }
          node.classList.remove('reveal-hidden');
          node.classList.add('reveal-visible');
          observer.unobserve(node);
        }
      });
    },
    { threshold }
  );

  observer.observe(node);

  return {
    destroy() {
      observer.disconnect();
    },
  };
}


(() => {
  'use strict';

  // Keep the readable HTML fallback if the locally bundled renderer is unavailable.
  if (!window.katex) return;
  document.querySelectorAll('[data-tex]').forEach((node) => {
    try {
      window.katex.render(node.dataset.tex, node, {
        displayMode: node.classList.contains('math-display'),
        output: 'htmlAndMathml',
        throwOnError: true,
        trust: false,
        strict: 'warn'
      });
      node.classList.add('math-rendered');
    } catch (error) {
      // A malformed formula must not prevent the remaining lesson or experiments from loading.
      console.error('Math rendering failed:', node.dataset.tex, error);
    }
  });
})();

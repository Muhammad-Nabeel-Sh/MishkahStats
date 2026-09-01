/**
 * Shared state for the unified LaTeX modal.
 *
 * Any component (currently RichText) calls `latexModal.open(tex)` and the
 * single `<LatexModal />` mounted in App.svelte renders it — one modal
 * instance for the whole app, draggable and glassmorphism-styled.
 */
class LatexModalState {
  tex = $state<string | null>(null);

  open(tex: string) {
    this.tex = tex;
  }

  close() {
    this.tex = null;
  }
}

export const latexModal = new LatexModalState();

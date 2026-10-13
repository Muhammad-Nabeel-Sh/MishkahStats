<script lang="ts">
  import { untrack } from "svelte";
  import { EditorState } from "@codemirror/state";
  import { EditorView, keymap } from "@codemirror/view";
  import { basicSetup } from "codemirror";
  import { python } from "@codemirror/lang-python";
  import { StreamLanguage } from "@codemirror/language";
  import { r } from "@codemirror/legacy-modes/mode/r";
  import { oneDark } from "@codemirror/theme-one-dark";

  interface Props {
    value?: string;
    language?: "python" | "r";
    onrun?: () => void;
    readonly?: boolean;
  }

  let {
    value = $bindable(""),
    language = "python",
    onrun,
    readonly = false,
  }: Props = $props();

  let host = $state<HTMLDivElement | undefined>();
  let view: EditorView | null = null;

  function extensions(lang: "python" | "r") {
    const languageExt = lang === "r" ? StreamLanguage.define(r) : python();
    return [
      basicSetup,
      languageExt,
      oneDark,
      EditorState.readOnly.of(readonly),
      EditorView.theme({
        "&": { fontSize: "13px", height: "100%" },
        ".cm-scroller": { fontFamily: "var(--font-mono, monospace)", lineHeight: "1.5" },
        ".cm-content": { minHeight: "260px" },
      }),
      EditorView.updateListener.of((u) => {
        if (u.docChanged) value = u.state.doc.toString();
      }),
      keymap.of([
        {
          key: "Mod-Enter",
          run: () => {
            onrun?.();
            return true;
          },
        },
      ]),
    ];
  }

  // (Re)create the editor when the language changes (or on mount).
  $effect(() => {
    const lang = language;
    const parent = host;
    if (!parent) return;
    const initial = untrack(() => value);
    const v = new EditorView({
      doc: initial,
      extensions: extensions(lang),
      parent,
    });
    view = v;
    return () => {
      v.destroy();
      if (view === v) view = null;
    };
  });

  // Push external value changes (loading an example / history replay) into doc.
  $effect(() => {
    const v = view;
    const val = value;
    if (!v) return;
    if (v.state.doc.toString() !== val) {
      v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: val } });
    }
  });
</script>

<div class="editor-host" bind:this={host}></div>

<style>
  .editor-host {
    height: 100%;
    min-height: 300px;
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: var(--radius, 10px);
    overflow: hidden;
  }
  .editor-host :global(.cm-editor) {
    height: 100%;
  }
</style>

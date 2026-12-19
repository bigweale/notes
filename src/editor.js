// Live-preview Markdown editor built on CodeMirror 6.
// Markdown renders in place as you type; the raw syntax reappears on the
// line(s) your cursor is on so you can edit it.
// Build: npm install && npm run build   (writes editor.bundle.js)
import { EditorView, Decoration, ViewPlugin, WidgetType, keymap, placeholder, drawSelection } from '@codemirror/view';
import { EditorState, EditorSelection, Compartment } from '@codemirror/state';
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands';
import { searchKeymap, highlightSelectionMatches } from '@codemirror/search';
import { syntaxTree, syntaxHighlighting, HighlightStyle, indentUnit } from '@codemirror/language';
import { markdown, markdownLanguage } from '@codemirror/lang-markdown';
import { tags as t } from '@lezer/highlight';

const WIKI = /\[\[([^\[\]|\n]+)(?:\|([^\[\]\n]+))?\]\]/g;

class CheckboxWidget extends WidgetType {
  constructor(checked, pos) { super(); this.checked = checked; this.pos = pos; }
  eq(o) { return o.checked === this.checked && o.pos === this.pos; }
  toDOM(view) {
    const box = document.createElement('input');
    box.type = 'checkbox'; box.checked = this.checked; box.className = 'cm-task-box';
    box.addEventListener('mousedown', e => e.preventDefault());
    box.addEventListener('click', e => {
      e.preventDefault();
      view.dispatch({ changes: { from: this.pos + 1, to: this.pos + 2, insert: this.checked ? ' ' : 'x' } });
    });
    return box;
  }
  ignoreEvent() { return true; }
}
class BulletWidget extends WidgetType {
  eq() { return true; }
  toDOM() { const s = document.createElement('span'); s.className = 'cm-bullet'; s.textContent = '•'; return s; }
}
class RuleWidget extends WidgetType {
  eq() { return true; }
  toDOM() { const s = document.createElement('span'); s.className = 'cm-hr'; return s; }
}

const hide = Decoration.replace({});
const bullet = Decoration.replace({ widget: new BulletWidget() });
const rule = Decoration.replace({ widget: new RuleWidget() });
const line = cls => Decoration.line({ class: cls });
const mark = (cls, attrs) => Decoration.mark({ class: cls, attributes: attrs });

function activeLines(view) {
  const set = new Set();
  if (!view.hasFocus) return set;
  for (const r of view.state.selection.ranges) {
    const a = view.state.doc.lineAt(r.from).number, b = view.state.doc.lineAt(r.to).number;
    for (let i = a; i <= b; i++) set.add(i);
  }
  return set;
}

function build(view, isKnown) {
  const doc = view.state.doc, act = activeLines(view), out = [];
  const lineNo = pos => doc.lineAt(pos).number;
  const inactive = pos => !act.has(lineNo(pos));
  const codeRanges = [];
  for (const { from, to } of view.visibleRanges) {
    syntaxTree(view.state).iterate({
      from, to,
      enter: n => {
        const name = n.name;
        let m;
        if ((m = /^ATXHeading(\d)$/.exec(name)) || (m = /^SetextHeading(\d)$/.exec(name))) {
          out.push(line('cm-h cm-h' + m[1]).range(doc.lineAt(n.from).from));
        } else if (name === 'HeaderMark') {
          if (inactive(n.from)) {
            const end = doc.sliceString(n.to, n.to + 1) === ' ' ? n.to + 1 : n.to;
            const ln = doc.lineAt(n.from);
            if (n.from === ln.from || doc.sliceString(ln.from, n.from).trim() === '') out.push(hide.range(n.from, end));
          }
        } else if (name === 'StrongEmphasis') out.push(mark('cm-strong').range(n.from, n.to));
        else if (name === 'Emphasis') out.push(mark('cm-em').range(n.from, n.to));
        else if (name === 'Strikethrough') out.push(mark('cm-strike').range(n.from, n.to));
        else if (name === 'InlineCode') out.push(mark('cm-icode').range(n.from, n.to));
        else if (name === 'EmphasisMark' || name === 'StrikethroughMark' || (name === 'CodeMark' && n.node.parent && n.node.parent.name === 'InlineCode')) {
          if (inactive(n.from)) out.push(hide.range(n.from, n.to));
        } else if (name === 'Link') {
          const urlNode = n.node.getChild('URL');
          if (!urlNode) return false;   // reference-style or the inside of a [[wiki link]]
          const url = doc.sliceString(urlNode.from, urlNode.to);
          out.push(mark('cm-link', { 'data-href': url }).range(n.from, n.to));
          if (inactive(n.from)) {
            const marks = n.node.getChildren('LinkMark');
            if (marks.length >= 2) {
              out.push(hide.range(marks[0].from, marks[0].to));          // [
              out.push(hide.range(marks[1].from, n.to));                  // ](url)
            }
          }
          return false;
        } else if (name === 'Blockquote') {
          for (let p = n.from; p <= n.to;) { const l = doc.lineAt(p); out.push(line('cm-quote').range(l.from)); p = l.to + 1; }
        } else if (name === 'QuoteMark') {
          if (inactive(n.from)) out.push(hide.range(n.from, doc.sliceString(n.to, n.to + 1) === ' ' ? n.to + 1 : n.to));
        } else if (name === 'FencedCode' || name === 'CodeBlock') {
          codeRanges.push([n.from, n.to]);
          for (let p = n.from; p <= n.to;) {
            const l = doc.lineAt(p);
            const edge = name === 'FencedCode' && (l.from === doc.lineAt(n.from).from || l.number === lineNo(n.to));
            out.push(line('cm-codeblock' + (edge ? ' cm-codefence' : '')).range(l.from)); p = l.to + 1;
          }
          return false;
        } else if (name === 'HorizontalRule') {
          if (inactive(n.from)) out.push(rule.range(n.from, n.to));
        } else if (name === 'ListMark') {
          const text = doc.sliceString(n.from, n.to);
          const task = n.node.nextSibling && n.node.nextSibling.name === 'Task';
          if (!task && /^[-*+]$/.test(text) && inactive(n.from)) out.push(bullet.range(n.from, n.to));
          if (task && inactive(n.from)) out.push(hide.range(n.from, n.node.nextSibling.from));
        } else if (name === 'TaskMarker') {
          const checked = /x/i.test(doc.sliceString(n.from, n.to));
          if (checked) out.push(line('cm-task-done').range(doc.lineAt(n.from).from));
          if (inactive(n.from)) out.push(Decoration.replace({ widget: new CheckboxWidget(checked, n.from) }).range(n.from, n.to));
        }
      },
    });
    // [[wiki links]] (not part of the markdown grammar)
    const text = doc.sliceString(from, to);
    for (const w of text.matchAll(WIKI)) {
      const s = from + w.index, e = s + w[0].length;
      if (codeRanges.some(([a, b]) => s >= a && s < b)) continue;
      const target = w[1].trim();
      out.push(mark('cm-wiki' + (isKnown(target) ? '' : ' cm-wiki-missing'), { 'data-wiki': target }).range(s, e));
      if (inactive(s)) {
        out.push(hide.range(s, s + 2));
        if (w[2]) out.push(hide.range(s + 2, s + 2 + w[1].length + 1));   // hide "target|" when aliased
        out.push(hide.range(e - 2, e));
      }
    }
  }
  return Decoration.set(out, true);
}

function livePreview(isKnown) {
  return ViewPlugin.fromClass(class {
    constructor(view) { this.decorations = build(view, isKnown); }
    update(u) {
      if (u.docChanged || u.viewportChanged || u.selectionSet || u.focusChanged || u.transactions.some(tr => tr.isUserEvent('refresh')))
        this.decorations = build(u.view, isKnown);
    }
  }, { decorations: v => v.decorations });
}

const highlight = HighlightStyle.define([
  { tag: t.heading, fontWeight: '700' },
  { tag: t.strong, fontWeight: '700' },
  { tag: t.emphasis, fontStyle: 'italic' },
  { tag: t.strikethrough, textDecoration: 'line-through' },
  { tag: [t.processingInstruction, t.meta, t.contentSeparator], color: 'var(--muted)' },
  { tag: t.url, color: 'var(--muted)' },
  { tag: t.monospace, fontFamily: 'var(--mono)' },
]);

// wrap the selection in a marker, or remove it if already wrapped
function wrapCmd(markText) {
  return view => {
    const { state } = view, L = markText.length;
    view.dispatch(state.update(state.changeByRange(r => {
      const before = state.sliceDoc(r.from - L, r.from), after = state.sliceDoc(r.to, r.to + L);
      if (before === markText && after === markText)
        return { changes: [{ from: r.from - L, to: r.from }, { from: r.to, to: r.to + L }], range: EditorSelection.range(r.from - L, r.to - L) };
      return { changes: [{ from: r.from, insert: markText }, { from: r.to, insert: markText }], range: EditorSelection.range(r.from + L, r.to + L) };
    }), { scrollIntoView: true, userEvent: 'input' }));
    return true;
  };
}

export function createEditor(parent, opts) {
  const editable = new Compartment();
  let silent = false;
  const view = new EditorView({
    parent,
    state: EditorState.create({
      doc: '',
      extensions: [
        history(), drawSelection(), highlightSelectionMatches(),
        indentUnit.of('  '), EditorState.tabSize.of(2),
        EditorView.lineWrapping,
        markdown({ base: markdownLanguage, addKeymap: true }),
        syntaxHighlighting(highlight),
        livePreview(opts.isKnown || (() => true)),
        placeholder(opts.placeholder || ''),
        keymap.of([
          { key: 'Mod-b', run: wrapCmd('**') }, { key: 'Mod-i', run: wrapCmd('*') },
          indentWithTab, ...defaultKeymap, ...historyKeymap, ...searchKeymap,
        ]),
        editable.of(EditorView.editable.of(false)),
        EditorView.contentAttributes.of({ spellcheck: 'true', autocorrect: 'on', autocapitalize: 'sentences' }),
        EditorView.updateListener.of(u => { if (u.docChanged && !silent) opts.onChange && opts.onChange(); }),
        EditorView.domEventHandlers({
          mousedown(e, view) {
            const el = e.target.closest && (e.target.closest('.cm-wiki') || e.target.closest('.cm-link'));
            if (!el) return false;
            const pos = view.posAtDOM(el), onActive = view.hasFocus &&
              view.state.selection.ranges.some(r => view.state.doc.lineAt(r.head).number === view.state.doc.lineAt(pos).number);
            if (onActive && !(e.metaKey || e.ctrlKey)) return false;   // editing this line: let the click place the cursor
            e.preventDefault();
            if (el.dataset.wiki) opts.onWiki && opts.onWiki(el.dataset.wiki);
            else if (el.dataset.href) opts.onLink && opts.onLink(el.dataset.href);
            return true;
          },
        }),
      ],
    }),
  });
  return {
    view,
    get value() { return view.state.doc.toString(); },
    set value(text) {
      silent = true;
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text }, selection: { anchor: 0 } });
      silent = false;
      view.scrollDOM.scrollTop = 0;
    },
    set disabled(d) { view.dispatch({ effects: editable.reconfigure(EditorView.editable.of(!d)) }); },
    focus() { view.focus(); },
    cursorToEnd() { view.dispatch({ selection: { anchor: view.state.doc.length }, scrollIntoView: true }); view.focus(); },
    refresh() { view.dispatch({ userEvent: 'refresh' }); },
  };
}
window.MdEditor = { createEditor };

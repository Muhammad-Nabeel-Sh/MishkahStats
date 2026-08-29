/// <reference types="vite/client" />

declare module "*.wasm?url" {
  const src: string;
  export default src;
}

declare module "plotly.js-dist-min" {
  const Plotly: any;
  export default Plotly;
}

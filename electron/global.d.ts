export {};
declare global {
  interface Window {
    nebrasDesktop?: {
      minimize: () => Promise<void>;
      toggleMaximize: () => Promise<boolean>;
      close: () => Promise<void>;
      openExternal: (url: string) => Promise<void>;
    };
  }
}

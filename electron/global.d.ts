export {};
declare global {
  interface Window {
    jarvisDesktop?: {
      minimize: () => Promise<void>;
      toggleMaximize: () => Promise<boolean>;
      close: () => Promise<void>;
      openExternal: (url: string) => Promise<void>;
    };
  }
}

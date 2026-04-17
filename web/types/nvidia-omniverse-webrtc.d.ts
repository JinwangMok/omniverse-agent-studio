declare module '@nvidia/omniverse-webrtc-streaming-library' {
  export const AppStreamer: {
    connect(cfg: any, cbs: any): any;
    sendMessage(msg: any): void;
  };
}

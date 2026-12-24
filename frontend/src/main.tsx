import React from 'react';
import ReactDOM from 'react-dom/client';
import { ConfigProvider } from 'antd';
import 'antd/dist/reset.css';
import App from './App';
import './styles.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#0d2136',
          colorInfo: '#0d2136',
          colorSuccess: '#2c6a4d',
          colorWarning: '#a6722b',
          colorError: '#9c2f27',
          colorTextBase: '#16273a',
          colorLink: '#0d2136',
          borderRadius: 2,
          controlHeight: 40,
          fontFamily: '"Noto Sans SC", "PingFang SC", "Microsoft YaHei", "Segoe UI", sans-serif',
        },
        components: {
          Button: {
            fontWeight: 600,
            primaryShadow: 'none',
            defaultShadow: 'none',
            dangerShadow: 'none',
          },
          Modal: {
            titleFontSize: 21,
          },
          Drawer: {
            colorBgElevated: '#ffffff',
          },
          Input: {
            activeShadow: '0 0 0 2px rgba(13, 33, 54, 0.12)',
          },
        },
      }}
    >
      <App />
    </ConfigProvider>
  </React.StrictMode>,
);

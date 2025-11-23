"use client";

import { SessionProvider } from "next-auth/react";
// frontend/src/app/page.tsx
// インデックスページ（すでにあるやつ）
import MainPage from "./components/MainPage";

const Index = () => {
  return (
    <>
      {/* ヘッダーとかレイアウト */}
      <section>
        {/* 認証まわり */}
        <SessionProvider>
          <MainPage /> {/* ここにマップ付きのメイン画面 */}
        </SessionProvider>
      </section>
    </>
  );
};

export default Index;


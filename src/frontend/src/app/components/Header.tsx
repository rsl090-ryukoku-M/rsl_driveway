import Link from "next/link";
import React from "react";
import AccountMenu from "./ui/AccountMenu"; // <- 追加
import { ButtonSignIn } from "./auth/ButtonSignIn"; // <- 追加
import { auth } from "@/auth"; // <- 追加

const Header = async () => {
  // <- asyncを追加
  const session = await auth(); // <- 追加
  return (
    <header className="flex items-center justify-between bg-blue-600 px-8 py-4 text-white">
      <div>
        <h1 className="text-2xl font-extrabold">
          <Link href="/">rsl_driveway</Link>
        </h1>
      </div>
      <div>
        <nav className="flex items-center justify-between text-sm font-medium">
          <div className="p-2">
            <Link href="/about/">About</Link>
          </div>
          {/* ↓修正 */}
          {!session?.user ? (
            <div className="p-2">
              <ButtonSignIn provider="Google" />
            </div>
          ) : (
            <AccountMenu />
          )}
          {/* ↑修正 */}
        </nav>
      </div>
    </header>
  );
};

export default Header;
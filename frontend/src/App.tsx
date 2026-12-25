import { useEffect, useState } from "react";
import { clearToken, getToken, whenLoggedOut } from "./api";
import { Documents } from "./pages/Documents";
import { Login } from "./pages/Login";
import { Progress } from "./pages/Progress";
import { Settings } from "./pages/Settings";
import { Tutor } from "./pages/Tutor";

const PAGES = { Documents, Tutor, Progress, Settings };
type PageName = keyof typeof PAGES;

export function App() {
  const [loggedIn, setLoggedIn] = useState(getToken() !== null);
  const [page, setPage] = useState<PageName>("Documents");

  useEffect(() => whenLoggedOut(() => setLoggedIn(false)), []);

  if (!loggedIn) return <Login onLogin={() => setLoggedIn(true)} />;

  const Page = PAGES[page];
  return (
    <>
      <header>
        <strong>StudyPilot</strong>
        <nav>
          {(Object.keys(PAGES) as PageName[]).map((name) => (
            <button
              key={name}
              aria-current={name === page ? "page" : undefined}
              onClick={() => setPage(name)}
            >
              {name}
            </button>
          ))}
        </nav>
        <button
          onClick={() => {
            clearToken();
            setLoggedIn(false);
          }}
        >
          Log out
        </button>
      </header>
      <main>
        <Page />
      </main>
    </>
  );
}

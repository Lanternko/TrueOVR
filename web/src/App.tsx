import { lazy, Suspense, Component, type ReactNode } from "react";
import { AppShell } from "./components/AppShell";
import { Skeleton, EmptyState } from "./components";
import { useRoute } from "./lib/navigation";
const Home = lazy(() => import("./pages/HomePage"));
const Player = lazy(() => import("./pages/PlayerProfilePage"));
const Team = lazy(() => import("./pages/TeamHubPage"));
const Games = lazy(() => import("./pages/GamesPage"));
const Players = lazy(() => import("./pages/PlayersPage"));
const Teams = lazy(() => import("./pages/TeamsPage"));
const Trade = lazy(() => import("./pages/TradePage"));
class Boundary extends Component<{ children: ReactNode }> {
  state = { error: false };
  static getDerivedStateFromError() {
    return { error: true };
  }
  render() {
    return this.state.error ? (
      <EmptyState retry={() => location.reload()} />
    ) : (
      this.props.children
    );
  }
}
export default function App() {
  const { section, id, key } = useRoute();
  return (
    <AppShell active={section}>
      <Boundary key={key}>
        <Suspense fallback={<Skeleton />}>
          {section === "home" ? (
            <Home />
          ) : section === "teams" ? (
            id ? (
              <Team abbr={id.toUpperCase()} />
            ) : (
              <Teams />
            )
          ) : section === "players" ? (
            id ? (
              <Player id={id} />
            ) : (
              <Players />
            )
          ) : section === "trade" ? (
            <Trade />
          ) : section === "games" ? (
            <Games />
          ) : (
            <EmptyState>找不到頁面</EmptyState>
          )}
        </Suspense>
      </Boundary>
    </AppShell>
  );
}

import React from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import Face from "./pages/Face";
import Media from "./pages/Media";
import Io from "./pages/Io";
import Bad from "./pages/Bad";
import Spare from "./pages/Spare";
import MapTable from "./pages/MapTable";
import Inflight from "./pages/Inflight";
import Wear from "./pages/Wear";
import Erase from "./pages/Erase";
import Trail from "./pages/Trail";
import Verify from "./pages/Verify";
import Rules from "./pages/Rules";

const links = [
  ["/", "盘面"],
  ["/media", "介质"],
  ["/io", "读写"],
  ["/bad", "坏块"],
  ["/spare", "备块"],
  ["/map", "映射"],
  ["/inflight", "在途"],
  ["/wear", "磨损"],
  ["/erase", "擦除"],
  ["/trail", "迁迹"],
  ["/verify", "核读"],
  ["/rules", "块规"],
];

export default function App() {
  return (
    <div className="shell">
      <header className="stamp">
        <div className="mark">楔</div>
        <div>
          <div className="stamp-name">备块楔</div>
          <div className="stamp-sub">读写打到坏块就改指备用块。磨损、软错、擦除和半截迁写都要和映射对上。</div>
        </div>
      </header>
      <div className="body">
        <main className="stage">
          <Routes>
            <Route path="/" element={<Face />} />
            <Route path="/media" element={<Media />} />
            <Route path="/io" element={<Io />} />
            <Route path="/bad" element={<Bad />} />
            <Route path="/spare" element={<Spare />} />
            <Route path="/map" element={<MapTable />} />
            <Route path="/inflight" element={<Inflight />} />
            <Route path="/wear" element={<Wear />} />
            <Route path="/erase" element={<Erase />} />
            <Route path="/trail" element={<Trail />} />
            <Route path="/verify" element={<Verify />} />
            <Route path="/rules" element={<Rules />} />
          </Routes>
        </main>
        <nav className="rail">
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "rail-on" : "")}>
              {label}
            </NavLink>
          ))}
        </nav>
      </div>
    </div>
  );
}

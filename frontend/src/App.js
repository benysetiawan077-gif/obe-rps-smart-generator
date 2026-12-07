import "@/App.css";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Show, SignIn, SignUp } from "@clerk/react";
import ClerkAuthProvider from "@/components/auth/ClerkAuthProvider";
import { Toaster } from "@/components/ui/sonner";
import AppShell from "@/components/AppShell";
import Landing from "@/pages/Landing";
import Dashboard from "@/pages/Dashboard";
import RpsArchive from "@/pages/RpsArchive";
import NewRps from "@/pages/NewRps";
import RpsEditor from "@/pages/RpsEditor";
import MasterData from "@/pages/MasterData";
import AiTools from "@/pages/AiTools";
import Profile from "@/pages/Profile";
import AdminSettings from "@/pages/AdminSettings";
import Privacy from "@/pages/Privacy";
import Verification from "@/pages/Verification";

const AuthPage = ({ children }) => (
  <div className="min-h-screen grid lg:grid-cols-2 bg-white">
    <div className="hidden lg:flex relative grain bg-[#7F0020] text-white p-12 flex-col justify-between overflow-hidden">
      <div className="font-serif-display text-2xl font-bold">OBE-RPS <span className="text-[#D4AF37]">Smart Generator</span></div>
      <div>
        <p className="font-serif-display text-4xl leading-tight font-bold">Susun RPS berbasis OBE<br />dengan presisi akademik.</p>
        <p className="mt-4 text-white/80 max-w-md">Generator RPS A–P, rencana 16 pertemuan, rubrik, serta naskah soal UTS/UAS — dengan Generator Cerdas.</p>
      </div>
      <div className="text-xs text-white/60">Untuk dosen perguruan tinggi di Indonesia</div>
    </div>
    <div className="flex items-center justify-center p-6">{children}</div>
  </div>
);

const Protected = ({ children }) => (
  <>
    <Show when="signed-in"><AppShell>{children}</AppShell></Show>
    <Show when="signed-out"><Navigate to="/sign-in" replace /></Show>
  </>
);

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <ClerkAuthProvider>
          <Routes>
            <Route path="/" element={<><Show when="signed-in"><AppShell><Dashboard /></AppShell></Show><Show when="signed-out"><Landing /></Show></>} />
            <Route path="/sign-in/*" element={<AuthPage><SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" withSignUp /></AuthPage>} />
            <Route path="/sign-up/*" element={<AuthPage><SignUp routing="path" path="/sign-up" signInUrl="/sign-in" /></AuthPage>} />
            <Route path="/rps" element={<Protected><RpsArchive /></Protected>} />
            <Route path="/rps/baru" element={<Protected><NewRps /></Protected>} />
            <Route path="/rps/:id" element={<Protected><RpsEditor /></Protected>} />
            <Route path="/data-master" element={<Protected><MasterData /></Protected>} />
            <Route path="/alat-ai" element={<Protected><AiTools /></Protected>} />
            <Route path="/profil" element={<Protected><Profile /></Protected>} />
            <Route path="/admin" element={<Protected><AdminSettings /></Protected>} />
            <Route path="/verifikasi" element={<Protected><Verification /></Protected>} />
            <Route path="/privasi" element={<Privacy />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </ClerkAuthProvider>
      </BrowserRouter>
      <Toaster richColors position="top-right" />
    </div>
  );
}

export default App;

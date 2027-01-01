import React, { Suspense, lazy } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, useLocation } from 'react-router-dom';
import ToolSelectorPage from './components/ToolSelectorPage';
import ChatInterface from './components/ChatInterface';
import TrendingPage from './components/TrendingPage';
import MyCallsPage from './components/MyCallsPage';
import LearningPage from './components/LearningPage';
import BasketBuilderPage from './BasketBuilderPage';
import PracticePage from './components/PracticePage';
import AccountPage from './components/AccountPage';
import { VerifyPage, ResetPage } from './components/EmailLinkPage';
import WelcomePage from './components/WelcomePage';
import BrainPage from './components/BrainPage';
import ReelPage from './components/ReelPage';
import StoryPage from './components/StoryPage';
import JourneyPage from './components/JourneyPage';
import YesNoPage from './components/YesNoPage';
import HQPage from './components/HQPage';
import AgreementGate from './components/AgreementGate';
import { TermsPage, PrivacyPage, DeleteAccountPage } from './components/LegalPages';
import MethodsPage from './components/MethodsPage';
import ReviewPage from './components/ReviewPage';
import { useAccount } from './lib/auth';

// Heavier, less-used screens load on demand.

function Loading() {
  return <div className="min-h-screen bg-slate-950 text-slate-400 flex items-center justify-center">Loading…</div>;
}

// Everything except the welcome, account, email-link and News screens needs a logged-in account.
function Gate({ children }) {
  const account = useAccount();
  const loc = useLocation();
  if (account) return children;
  const here = loc.pathname + loc.search;
  return <Navigate to={here === '/select-tool' ? '/welcome' : `/welcome?next=${encodeURIComponent(here)}`} replace />;
}
const g = (el) => <Gate>{el}</Gate>;

export default function App() {
  return (
    <Router>
      <Suspense fallback={<Loading />}>
        <AgreementGate>
        <Routes>
          <Route path="/" element={<Navigate to="/select-tool" replace />} />
          <Route path="/select-tool" element={g(<ToolSelectorPage />)} />
          <Route path="/chat" element={g(<ChatInterface />)} />
          <Route path="/trending" element={<TrendingPage />} />
          <Route path="/hot-trades" element={<Navigate to="/trending" replace />} />
          <Route path="/my" element={g(<MyCallsPage />)} />
          <Route path="/learning" element={<LearningPage />} />
          <Route path="/welcome" element={<WelcomePage />} />
          <Route path="/brain" element={<BrainPage />} />
          <Route path="/live" element={<BrainPage viewOnly />} />
          <Route path="/reel" element={<ReelPage />} />
          <Route path="/story" element={<StoryPage />} />
          <Route path="/account" element={<AccountPage />} />
          <Route path="/journey" element={<JourneyPage />} />
          <Route path="/verify" element={<VerifyPage />} />
          <Route path="/reset" element={<ResetPage />} />
          <Route path="/methods" element={<MethodsPage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/terms" element={<TermsPage />} />
          <Route path="/privacy" element={<PrivacyPage />} />
          <Route path="/delete-account" element={<DeleteAccountPage />} />
          <Route path="/basket-builder" element={g(<BasketBuilderPage />)} />
          <Route path="/portfolio" element={g(<PracticePage />)} />
          <Route path="/yes-no" element={g(<YesNoPage />)} />
          <Route path="/close-call" element={g(<YesNoPage />)} />
          <Route path="/hq" element={g(<HQPage />)} />
          <Route path="*" element={<Navigate to="/select-tool" replace />} />
        </Routes>
        </AgreementGate>
      </Suspense>
    </Router>
  );
}

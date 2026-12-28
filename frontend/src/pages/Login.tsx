import { AlertCircle, ArrowRight, CheckCircle2, Eye, EyeOff, Loader2, Lock, Mail, MessageSquare, Network, Scan } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { BrandMark } from "../components/Layout";
import { useAuth } from "../state";

const DEMO_EMAIL = "admin@trustlens.local";
const DEMO_PASSWORD = "TrustLens#2026";

export default function LoginPage() {
  const { user, checking, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState(DEMO_EMAIL);
  const [password, setPassword] = useState(DEMO_PASSWORD);
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (user && !checking) {
    const from = (location.state as { from?: string } | null)?.from ?? "/";
    return <Navigate to={from} replace />;
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (submitting) return;
    setError(null);
    if (!email.trim() || !password) {
      setError("Enter your email and password.");
      return;
    }
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      const from = (location.state as { from?: string } | null)?.from ?? "/";
      navigate(from, { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed. Try again.");
      setSubmitting(false);
    }
  };

  return (
    <div className="login-page">
      <section className="login-hero">
        <div className="login-hero-grid" aria-hidden="true" />
        <div className="login-hero-top">
          <BrandMark size={38} />
          <div className="login-brand-text">
            <strong>TrustLens</strong>
            <span>Content integrity for commerce</span>
          </div>
        </div>

        <div className="login-hero-copy">
          <span className="hero-pill">
            <span className="pulse-dot" /> Explainable fraud-risk detection
          </span>
          <h1>
            See what others miss.
            <br />
            <span>Explain why it matters.</span>
          </h1>
          <p className="hero-lead">
            TrustLens helps marketplace moderation teams find synthetic product images, suspicious review language and coordinated accounts — then shows the evidence behind every score.
          </p>

          <div className="hero-signals" aria-label="How TrustLens sees a listing">
            <div className="hero-signal">
              <span className="hero-signal-icon image">
                <Scan size={17} />
              </span>
              <div>
                <strong>Vision</strong>
                <span>Is the product image likely AI-generated?</span>
              </div>
            </div>
            <div className="hero-signal">
              <span className="hero-signal-icon review">
                <MessageSquare size={17} />
              </span>
              <div>
                <strong>Language</strong>
                <span>Does the review text resemble deceptive writing?</span>
              </div>
            </div>
            <div className="hero-signal">
              <span className="hero-signal-icon behavior">
                <Network size={17} />
              </span>
              <div>
                <strong>Behaviour</strong>
                <span>Are accounts posting together, or unusually fast?</span>
              </div>
            </div>
          </div>

          <div className="hero-proof">
            <div>
              <strong>3</strong>
              <span>independent detection modules</span>
            </div>
            <div>
              <strong>1</strong>
              <span>explainable listing risk score</span>
            </div>
            <div>
              <strong>100%</strong>
              <span>local model inference</span>
            </div>
          </div>
        </div>

        <div className="login-hero-art" aria-hidden="true">
          <svg viewBox="0 0 420 420" fill="none">
            <circle cx="210" cy="210" r="168" stroke="rgba(199,242,107,0.16)" strokeWidth="1" />
            <circle cx="210" cy="210" r="126" stroke="rgba(199,242,107,0.24)" strokeWidth="1" strokeDasharray="4 8" />
            <circle cx="210" cy="210" r="84" stroke="rgba(199,242,107,0.36)" strokeWidth="1.5" />
            <circle cx="210" cy="210" r="40" stroke="#C7F26B" strokeWidth="2" />
            <circle cx="210" cy="210" r="10" fill="#C7F26B" />
            <path d="M276 276L352 352" stroke="#C7F26B" strokeWidth="8" strokeLinecap="round" />
            <circle cx="88" cy="126" r="4" fill="#C7F26B" />
            <circle cx="332" cy="150" r="3" fill="#84D8C5" />
            <circle cx="126" cy="308" r="3" fill="#F0B35B" />
          </svg>
        </div>
        <div className="login-hero-foot">
          <span>Built for e-commerce marketplaces, moderation teams and online retailers.</span>
          <span className="mono">TL / 01.26</span>
        </div>
      </section>

      <section className="login-panel">
        <div className="login-form-wrap">
          <div className="login-mobile-brand">
            <BrandMark size={34} />
            <strong>TrustLens</strong>
          </div>
          <div className="eyebrow">Analyst access</div>
          <h2>Sign in to your workspace</h2>
          <p className="login-sub">Review flagged listings, inspect evidence and record investigation decisions.</p>

          <form onSubmit={submit} noValidate>
            <div className="field">
              <label htmlFor="login-email">Work email</label>
              <div className="input-icon-wrap">
                <Mail size={16} />
                <input
                  id="login-email"
                  className="input input-with-icon"
                  type="email"
                  autoComplete="username"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="analyst@company.com"
                  disabled={submitting}
                />
              </div>
            </div>
            <div className="field">
              <label htmlFor="login-password">Password</label>
              <div className="input-icon-wrap">
                <Lock size={16} />
                <input
                  id="login-password"
                  className="input input-with-icon input-with-action"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="Your password"
                  disabled={submitting}
                />
                <button type="button" className="input-action" onClick={() => setShowPassword((current) => !current)} aria-label={showPassword ? "Hide password" : "Show password"}>
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={17} />
                <div>
                  <strong>{error}</strong>
                </div>
              </div>
            )}

            <button type="submit" className="btn btn-primary btn-lg login-submit" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 size={17} className="spin" /> Signing in…
                </>
              ) : (
                <>
                  Sign in <ArrowRight size={17} />
                </>
              )}
            </button>
          </form>

          <div className="demo-box">
            <div className="demo-box-head">
              <span className="demo-dot" />
              <strong>Local demo account</strong>
            </div>
            <p>This workspace comes with a sample dataset already analysed. Use these credentials to explore it.</p>
            <div className="demo-creds">
              <div>
                <span>Email</span>
                <code>{DEMO_EMAIL}</code>
              </div>
              <div>
                <span>Password</span>
                <code>{DEMO_PASSWORD}</code>
              </div>
            </div>
            <button
              type="button"
              className="link-btn"
              onClick={() => {
                setEmail(DEMO_EMAIL);
                setPassword(DEMO_PASSWORD);
                setError(null);
              }}
            >
              Fill demo credentials
            </button>
          </div>

          <div className="login-footnote">
            <CheckCircle2 size={14} />
            <span>All models run on this server. Listing data is not sent to a third party.</span>
          </div>
        </div>
      </section>
    </div>
  );
}

import React from 'react';
import { Link } from 'react-router-dom';
import logo from '../../assets/logo.png';
import './AuthLayout.css';

function Brand({ className }: { className: string }) {
  return (
    <Link to="/" className={className} aria-label="OraVisionAI home">
      <img src={logo} alt="" />
    </Link>
  );
}

/** Full-screen split layout: brand on the left, form on the right. */
export function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="auth-page">
      <aside className="auth-showcase">
        <svg className="auth-showcase-shapes" viewBox="0 0 760 800" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
          <path d="M-40 520C180 450 480 380 800 300V840H-40Z" />
          <path d="M270 450C330 590 400 700 480 840H800V300L650 340C700 470 740 610 760 760" />
          <path d="M450 405C500 520 520 660 510 840" />
        </svg>
        <Brand className="auth-brand" />
      </aside>
      <section className="auth-form-panel">
        <div className="auth-form-content">
          <Brand className="auth-brand auth-brand-compact" />
          {children}
          <p className="auth-form-footer">© {new Date().getFullYear()} OraVisionAI · <Link to="/">Back to home</Link></p>
        </div>
      </section>
    </div>
  );
}

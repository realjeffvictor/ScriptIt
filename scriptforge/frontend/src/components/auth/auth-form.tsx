'use client';

import Link from 'next/link';
import { FormEvent, useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';

import { api } from '@/lib/api';

type AuthMode = 'login' | 'register' | 'forgot' | 'reset' | 'profile';

export function AuthForm({ mode }: { mode: AuthMode }) {
  const router = useRouter();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [token, setToken] = useState('');
  const [profileEmail, setProfileEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  useEffect(() => {
    if (mode === 'reset') {
      setToken(new URLSearchParams(window.location.search).get('token') || '');
    }
    if (mode === 'profile') {
      api.me()
        .then((user) => {
          setName(user.name);
          setProfileEmail(user.email);
        })
        .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : 'Profile could not be loaded.'));
    }
  }, [mode]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setNotice('');
    setLoading(true);
    try {
      if (mode === 'login') {
        await api.login(email, password);
        router.replace('/dashboard');
        router.refresh();
      } else if (mode === 'register') {
        await api.register(name, email, password);
        router.replace('/dashboard');
        router.refresh();
      } else if (mode === 'forgot') {
        const result = await api.requestPasswordReset(email);
        setNotice(result.message);
      } else if (mode === 'reset') {
        const result = await api.resetPassword(token, password);
        setNotice(result.message);
      } else {
        const user = await api.updateProfile(name);
        setName(user.name);
        setNotice('Profile saved.');
      }
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The request could not be completed.');
    } finally {
      setLoading(false);
    }
  }

  const title = {
    login: 'Welcome back',
    register: 'Create your account',
    forgot: 'Reset your password',
    reset: 'Choose a new password',
    profile: 'Your profile',
  }[mode];
  const description = {
    login: 'Your story room is waiting.',
    register: 'A private workspace for every story you develop.',
    forgot: 'We will email a secure reset link if email delivery is configured.',
    reset: 'Password reset links expire after 30 minutes.',
    profile: 'Manage the name attached to your writing workspace.',
  }[mode];

  return (
    <main className="auth-page">
      <section className="auth-card">
        <Link href="/login" className="brand-lockup auth-brand">
          <span className="brand-mark">SF</span>
          <span>ScriptForge<small>STORY DEVELOPMENT</small></span>
        </Link>
        <p className="eyebrow">{mode === 'profile' ? 'Account' : 'Private writing workspace'}</p>
        <h1>{title}</h1>
        <p className="auth-description">{description}</p>
        <form className="auth-form" onSubmit={submit}>
          {(mode === 'register' || mode === 'profile') && (
            <label>Full name
              <input required minLength={1} maxLength={120} value={name} onChange={(event) => setName(event.target.value)} />
            </label>
          )}
          {mode !== 'reset' && (
            <label>Email
              <input
                type="email"
                required
                autoComplete="email"
                value={mode === 'profile' ? profileEmail : email}
                onChange={(event) => setEmail(event.target.value)}
                readOnly={mode === 'profile'}
              />
            </label>
          )}
          {['login', 'register', 'reset'].includes(mode) && (
            <label>{mode === 'reset' ? 'New password' : 'Password'}
              <input
                type="password"
                required
                minLength={mode === 'login' ? 1 : 10}
                maxLength={256}
                autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              {mode !== 'login' && <small>Use at least 10 characters.</small>}
            </label>
          )}
          {error && <p className="form-error" role="alert">{error}</p>}
          {notice && <p className="form-success" role="status">{notice}</p>}
          <button type="submit" className="primary-button" disabled={loading}>
            {loading ? 'Please wait…' : {
              login: 'Sign in',
              register: 'Create account',
              forgot: 'Send reset link',
              reset: 'Update password',
              profile: 'Save profile',
            }[mode]}
          </button>
        </form>
        <div className="auth-links">
          {mode === 'login' && <>
            <Link href="/forgot-password">Forgot password?</Link>
            <span>New to ScriptForge? <Link href="/register">Create account</Link></span>
          </>}
          {mode === 'register' && <span>Already have an account? <Link href="/login">Sign in</Link></span>}
          {(mode === 'forgot' || mode === 'reset') && <Link href="/login">Back to sign in</Link>}
          {mode === 'profile' && <Link href="/dashboard">Back to dashboard</Link>}
        </div>
      </section>
    </main>
  );
}

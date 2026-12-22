/**
 * Flood International: short inquiry form on the home page.
 *
 * 2026-12-17 (Nick): owners who are ready but don't want to pick a time leave
 * their details. Same delivery path as api/apply.js (Telegram/Slack alert +
 * owner email; either one = captured). Nothing is stored here: Nick logs the
 * lead in the company's prospect note. No email goes to the visitor; the page
 * shows the booking link instead.
 */

import nodemailer from 'nodemailer';
import { waitUntil } from '@vercel/functions';
import { alertChannels, withTimeout } from './lib/notify.js';

const INTERESTS = ['AI front desk', 'Follow-up systems', 'AI for your team', 'Not sure yet'];
const MAX = { name: 120, email: 160, company: 160, phone: 40, note: 600, utm: 120, url: 300 };
const FAILED = 'Something broke on our end. Please email king@floodinternational.com.';
const UNSURE = "We couldn't confirm this went through. Please don't send it again. Email king@floodinternational.com with your company name.";

const clean = (v, max) => (typeof v === 'string' ? v : '').trim().slice(0, max);
const isEmail = (e) => /^[^\s@,;<>"()]+@[^\s@,;<>"()]+\.[^\s@,;<>"()]{2,}$/.test(e);

const origins = () => {
  const list = ['https://floodinternational.com', 'https://www.floodinternational.com'];
  for (const h of [process.env.VERCEL_URL, process.env.VERCEL_BRANCH_URL]) if (h) list.push(`https://${h}`);
  return list;
};
const okOrigin = (o) => origins().includes(o)
  || (process.env.VERCEL_ENV !== 'production' && /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(o));

const hits = new Map();
function over(key, max, windowMs) {
  const now = Date.now();
  const recent = (hits.get(key) || []).filter((t) => now - t < windowMs);
  recent.push(now);
  hits.set(key, recent);
  if (hits.size > 5000) hits.clear();
  return recent.length > max;
}
const seen = new Map();   // email -> time of last captured inquiry (per warm instance)

// Resolves with the first channel that reports 'sent', or null once all have settled.
function firstSent(records) {
  return new Promise((resolve) => {
    const entries = Object.entries(records);
    let left = entries.length;
    for (const [k, p] of entries) {
      p.then((v) => {
        if (v === 'sent') resolve(k);
        if (--left === 0) resolve(null);
      });
    }
  });
}

// Next business day in Los Angeles, e.g. "Mon Dec 21" (weekends skipped; holidays not).
function replyBy(now = new Date()) {
  const d = new Date(now.toLocaleString('en-US', { timeZone: 'America/Los_Angeles' }));
  do { d.setDate(d.getDate() + 1); } while (d.getDay() === 0 || d.getDay() === 6);
  return d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' });
}

export default async function handler(req, res) {
  if (req.method === 'OPTIONS') return res.status(204).end();
  if (req.method !== 'POST') return res.status(405).json({ error: 'Method not allowed' });
  try {
    if (!okOrigin(String(req.headers.origin || ''))) return res.status(403).json({ error: 'Please use the form on floodinternational.com.' });
    const ip = String(req.headers['x-forwarded-for'] || '').split(',')[0].trim() || 'unknown';
    if (over(`ip:${ip}`, 5, 10 * 60 * 1000)) return res.status(429).json({ error: 'Too many requests. Please try again later.' });

    const b = req.body || {};
    if (clean(b.website_url_confirm, 10)) return res.status(200).json({ ok: true });   // honeypot

    const name = clean(b.name, MAX.name);
    const email = clean(b.email, MAX.email).toLowerCase();
    const company = clean(b.company, MAX.company);
    const phone = clean(b.phone, MAX.phone);
    const interest = clean(b.interest, 30);
    const note = clean(b.note, MAX.note);
    const page = clean(b.page, 40);
    const utm = ['utm_source', 'utm_medium', 'utm_campaign'].map((k) => (b[k] ? `${k}: ${clean(b[k], MAX.utm)}` : null)).filter(Boolean);
    const referrer = clean(b.referrer, MAX.url);

    if (!name) return res.status(400).json({ error: 'Please add your name.' });
    if (!isEmail(email)) return res.status(400).json({ error: 'That email address looks wrong.' });
    if (!company) return res.status(400).json({ error: 'Please add your company name.' });
    if (!INTERESTS.includes(interest)) return res.status(400).json({ error: 'Please choose what you are interested in.' });
    if (phone && phone.replace(/\D/g, '').length < 10) return res.status(400).json({ error: 'Please enter a 10-digit phone number, or leave it blank.' });

    const last = seen.get(email);
    if (last && Date.now() - last < 24 * 60 * 60 * 1000) return res.status(200).json({ ok: true, duplicate: true });

    const due = replyBy();
    const lines = [
      `INQUIRY: ${interest}`,
      `Name: ${name}`, `Email: ${email}`, `Phone: ${phone || '—'}`, `Company: ${company}`,
      `From page: ${page || '—'}`,
      note ? `\nIn their words:\n${note}` : null,
      '\n— Attribution —', ...utm, referrer ? `referrer: ${referrer}` : null,
      `Submitted: ${new Date().toISOString()}`,
      `\nReply by ${due} (next business day). Log it in the company note (FIELD OS → Calls).`,
    ].filter((l) => l !== null).join('\n');

    const ch = alertChannels({
      title: `📥 New inquiry: ${company} (${interest})`,
      fields: { Interest: interest, Name: name, Email: email, Phone: phone, Company: company, 'Their words': note.slice(0, 220), Page: page },
      footer: `Reply by ${due}. Log it in FIELD OS → Calls.`,
    }, { timeoutMs: 6000 });

    const user = process.env.GMAIL_USER;
    const mail = withTimeout((async () => {
      if (!user || !process.env.GMAIL_APP_PASSWORD) throw new Error('GMAIL creds not set');
      const t = nodemailer.createTransport({ service: 'gmail', auth: { user, pass: process.env.GMAIL_APP_PASSWORD }, connectionTimeout: 10000, greetingTimeout: 10000, socketTimeout: 20000 });
      await t.sendMail({
        from: `"Flood site" <${user}>`, to: process.env.LEAD_INBOX || user, replyTo: email,
        subject: `New inquiry: ${company.replace(/[\r\n\t]+/g, ' ')} (${interest})`, text: lines,
      });
    })(), 25000, 'owner email').then(() => 'sent', (e) => `failed: ${e.message}`);

    const results = { telegram: ch.telegram, slack: ch.slack, mail };
    const allRecords = Promise.all(Object.entries(results).map(([k, p]) => p.then((v) => [k, v])))
      .then((pairs) => { const r = Object.fromEntries(pairs); console.log('[inquiry] records', JSON.stringify(r)); return r; });
    // Answer as soon as one channel has the lead; the rest finish in the background.
    if (await firstSent(results)) {
      seen.set(email, Date.now());
      if (seen.size > 5000) seen.clear();
      waitUntil(allRecords);
      return res.status(200).json({ ok: true });
    }
    const r = await allRecords;
    const timedOut = Object.values(r).some((v) => /timeout|timed out/i.test(v));
    return timedOut ? res.status(202).json({ ok: false, pending: true, message: UNSURE }) : res.status(500).json({ error: FAILED });
  } catch (err) {
    console.error('[inquiry] Fatal:', err);
    return res.status(500).json({ error: FAILED });
  }
}

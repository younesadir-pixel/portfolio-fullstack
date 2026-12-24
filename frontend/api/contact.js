import nodemailer from 'nodemailer';

const RATE_LIMIT_WINDOW_MS = 60 * 60 * 1000;
const RATE_LIMIT_MAX = 5;
const ipHits = new Map();

function isRateLimited(ip) {
  const now = Date.now();
  const entry = ipHits.get(ip);
  if (!entry || now - entry.start > RATE_LIMIT_WINDOW_MS) {
    ipHits.set(ip, { start: now, count: 1 });
    return false;
  }
  entry.count += 1;
  return entry.count > RATE_LIMIT_MAX;
}

function hasLineBreak(value) {
  return /[\r\n]/.test(value);
}

export default async function handler(req, res) {
  if (req.method === 'OPTIONS') {
    return res.status(200).end();
  }

  if (req.method === 'GET') {
    return res.status(200).json({
      status: 'active',
      endpoint: '/api/contact/',
      method: 'POST',
      required_fields: ['name', 'email', 'subject', 'message'],
      description: 'Submit contact messages via POST to deliver email notifications to Gmail.',
    });
  }

  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed.' });
  }

  const forwarded = req.headers['x-forwarded-for'];
  const clientIp = (Array.isArray(forwarded) ? forwarded[0] : (forwarded || '')).split(',')[0].trim() || req.socket?.remoteAddress || 'unknown';
  if (isRateLimited(clientIp)) {
    return res.status(429).json({ error: 'Too many requests. Please wait before sending another message.' });
  }

  let body = req.body;
  if (typeof body === 'string') {
    try {
      body = JSON.parse(body);
    } catch {
      return res.status(400).json({ error: 'Invalid JSON payload.' });
    }
  }
  if (!body || typeof body !== 'object') {
    return res.status(400).json({ error: 'Invalid request body.' });
  }

  // Honeypot spam protection
  if (String(body.website || '').trim()) {
    return res.status(200).json({
      success: true,
      message: 'Your message has been sent successfully.',
      email_notification: 'sent',
    });
  }

  const name = String(body.name || '').trim();
  const email = String(body.email || '').trim();
  const subject = String(body.subject || '').trim();
  const message = String(body.message ?? body.body ?? '').trim();

  if (name.length < 2 || name.length > 100 || hasLineBreak(name)) {
    return res.status(400).json({ name: ['Please enter a valid name (2-100 characters).'] });
  }
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || hasLineBreak(email)) {
    return res.status(400).json({ email: ['Please enter a valid email address.'] });
  }
  if (subject.length < 2 || subject.length > 150 || hasLineBreak(subject)) {
    return res.status(400).json({ subject: ['Please enter a valid subject (2-150 characters).'] });
  }
  if (message.length < 5 || message.length > 5000) {
    return res.status(400).json({ message: ['Please enter a message (5-5000 characters).'] });
  }

  const gmailUser = process.env.GMAIL_USER || '';
  const gmailPassword = process.env.GMAIL_PASSWORD || '';
  const notificationEmail = process.env.NOTIFICATION_EMAIL || gmailUser;

  if (!gmailUser || !gmailPassword) {
    console.error('Contact API error: GMAIL_USER or GMAIL_PASSWORD is not configured.');
    return res.status(503).json({
      success: false,
      email_notification: 'not_configured',
      error: 'Email delivery is not configured on the server yet. Please email me directly at younesadir@gmail.com.',
    });
  }

  try {
    const transporter = nodemailer.createTransport({
      host: 'smtp.gmail.com',
      port: 465,
      secure: true,
      connectionTimeout: 10000,
      greetingTimeout: 10000,
      socketTimeout: 15000,
      auth: {
        user: gmailUser,
        pass: gmailPassword,
      },
    });

    await transporter.sendMail({
      from: `"Portfolio Contact" <${gmailUser}>`,
      to: notificationEmail,
      replyTo: email,
      subject: `[Portfolio Contact] ${subject} — from ${name}`,
      text: [
        'New contact message from your portfolio:',
        '',
        `Name: ${name}`,
        `Email: ${email}`,
        `Subject: ${subject}`,
        `Received: ${new Date().toISOString()}`,
        '',
        'Message:',
        message,
      ].join('\n'),
    });

    return res.status(201).json({
      success: true,
      message: 'Your message has been sent successfully.',
      email_notification: 'sent',
    });
  } catch (err) {
    console.error('Gmail SMTP delivery failed:', err?.message || err);
    return res.status(502).json({
      success: false,
      email_notification: 'failed',
      error: 'Email delivery failed right now. Please try again or email me directly at younesadir@gmail.com.',
    });
  }
}

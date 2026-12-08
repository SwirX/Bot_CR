import { Client, Query } from 'node-appwrite';

const ALLOWED_ACTIONS = new Set(['get_member_by_id', 'lookup_member_by_name']);
const callBuckets = new Map();
const RATE_LIMIT_WINDOW = 60000;
const MAX_CALLS_PER_WINDOW = 30;

function checkRateLimit(caller) {
  const now = Date.now();
  const timestamps = callBuckets.get(caller) || [];
  const valid = timestamps.filter(t => now - t < RATE_LIMIT_WINDOW);
  if (valid.length >= MAX_CALLS_PER_WINDOW) {
    return false;
  }
  valid.push(now);
  callBuckets.set(caller, valid);
  return true;
}

function sanitizeMember(raw) {
  if (!raw) return null;
  return {
    member_id: String(raw.member_id || raw.$id || raw.id || ''),
    display_name: String(raw.display_name || ''),
    lifecycle: String(raw.lifecycle || 'active'),
    unit: String(raw.unit || raw.cell || '')
  };
}

export default async ({ req, res, log, error }) => {
  // Strictly require authenticated Appwrite user identity; deny anonymous calls
  const caller = String(req.headers['x-appwrite-user-id'] || '').trim();
  if (!caller) {
    return res.json({ ok: false, error: 'Anonymous invocation is strictly forbidden. Authentication required.' }, 401);
  }

  const allowedCaller = String(process.env.ALLOWED_CALLER_USER_ID || '').trim();
  if (allowedCaller && caller !== allowedCaller) {
    return res.json({ ok: false, error: 'Unauthorized caller identity' }, 403);
  }

  // Parse body
  let body = {};
  if (typeof req.body === 'string') {
    try { body = JSON.parse(req.body); } catch (_) { return res.json({ ok: false, error: 'Invalid JSON body' }, 400); }
  } else if (typeof req.body === 'object' && req.body !== null) {
    body = req.body;
  }

  // Verify invocation secret if configured
  const expectedSecret = String(process.env.FUNCTION_INVOCATION_SECRET || '').trim();
  if (expectedSecret) {
    const secret = String(body.secret || '').trim();
    if (secret !== expectedSecret) {
      return res.json({ ok: false, error: 'Invalid or missing function invocation secret' }, 403);
    }
  }

  const action = String(body.action || '').trim();
  if (!ALLOWED_ACTIONS.has(action)) {
    return res.json({ ok: false, error: `Unauthorized action '${action}'. Only approved read queries are permitted.` }, 400);
  }

  if (!checkRateLimit(caller)) {
    return res.json({ ok: false, error: 'Rate limit exceeded (max 30 req/min)' }, 429);
  }

  const client = new Client()
    .setEndpoint(process.env.APPWRITE_FUNCTION_ENDPOINT || process.env.APPWRITE_ENDPOINT || 'https://appwrite.alibks.dev/v1')
    .setProject(process.env.APPWRITE_FUNCTION_PROJECT_ID || process.env.APPWRITE_PROJECT_ID || 'club-os-prod');

  // Use automatically injected ephemeral execution key with rows.read scope
  // In Appwrite execution, req.headers['x-appwrite-key'] or process.env.APPWRITE_FUNCTION_API_KEY
  const apiKey = req.headers['x-appwrite-key'] || process.env.APPWRITE_FUNCTION_API_KEY || process.env.APPWRITE_API_KEY || '';
  if (apiKey) {
    client.setKey(apiKey);
  }

  const databaseId = process.env.CLUB_OS_DATABASE_ID || 'club_os';
  const baseEndpoint = (process.env.APPWRITE_FUNCTION_ENDPOINT || process.env.APPWRITE_ENDPOINT || client.config.endpoint || 'https://appwrite.alibks.dev/v1').replace(/\/+$/, '');

  if (action === 'get_member_by_id') {
    const memberId = String(body.member_id || '').trim();
    if (!memberId || !/^[a-zA-Z0-9_\-\.]{1,36}$/.test(memberId)) {
      return res.json({ ok: false, error: 'Invalid member_id format' }, 400);
    }

    try {
      const url = new URL(`${baseEndpoint}/tablesdb/${databaseId}/tables/members/rows/${memberId}`);
      const row = await client.call('get', url);
      return res.json({ ok: true, member: sanitizeMember(row) });
    } catch (err) {
      log(`Member lookup error: ${err}`);
      return res.json({ ok: true, member: null });
    }
  }

  if (action === 'lookup_member_by_name') {
    const query = String(body.query || '').trim();
    if (!query || query.length < 3 || query.length > 50) {
      return res.json({ ok: false, error: 'Query length must be between 3 and 50 characters' }, 400);
    }

    const cleanQuery = query.replace(/[^\w\s\-]/g, '');
    try {
      // Query complete membership dataset at the database engine level
      const queries = [Query.contains('display_name', cleanQuery), Query.limit(10)];
      const url = new URL(`${baseEndpoint}/tablesdb/${databaseId}/tables/members/rows`);
      const searchRes = await client.call('get', url, {}, { queries });
      const rows = searchRes.rows || [];
      const matches = [];
      for (const r of rows) {
        const clean = sanitizeMember(r);
        if (clean) {
          matches.push(clean);
          if (matches.length >= 3) break;
        }
      }
      return res.json({ ok: true, members: matches });
    } catch (err) {
      error(`Search failure: ${err}`);
      return res.json({ ok: false, error: 'Search failed' }, 500);
    }
  }

  return res.json({ ok: false, error: 'Unknown error' }, 500);
};

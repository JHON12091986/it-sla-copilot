import api, { route } from '@forge/api';

function extractAdfText(node) {
  if (!node) return '';
  if (typeof node === 'string') return node;
  if (node.type === 'text' && typeof node.text === 'string') return node.text;
  if (Array.isArray(node.content)) {
    const sep = node.type === 'paragraph' ? '\n' : '';
    return node.content.map(extractAdfText).join(sep);
  }
  return '';
}

function buildAdfDocument(text) {
  const lines = String(text || '')
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);

  const paragraphs = (lines.length ? lines : ['Triage note']).map((line) => ({
    type: 'paragraph',
    content: [{ type: 'text', text: line }]
  }));

  return {
    type: 'doc',
    version: 1,
    content: paragraphs
  };
}

export async function fetchComments(payload) {
  try {
    const issueId = String(payload?.issueId || payload?.context?.jira?.issueKey || 'CLSD-5').trim();
    const res = await api.asUser().requestJira(
      route`/rest/api/3/issue/${issueId}/comment?maxResults=50`,
      { headers: { Accept: 'application/json' } }
    );

    if (!res.ok) {
      const errText = await res.text();
      console.error('fetchComments HTTP error:', res.status, errText);
      return { issueId, total: 0, comments: [], warning: `HTTP ${res.status}: ${errText}` };
    }

    const data = await res.json();
    const comments = (data.comments || []).map((c) => ({
      id: c.id,
      author: c.author?.displayName || 'Unknown',
      created: c.created,
      body: extractAdfText(c.body).trim()
    }));

    return { issueId, total: comments.length, comments };
  } catch (err) {
    console.error('fetchComments exception:', err);
    return { issueId: 'CLSD-5', total: 0, comments: [], warning: err?.message || 'Unexpected error' };
  }
}

export async function getIssueContext(payload) {
  try {
    const issueId = String(payload?.issueId || payload?.context?.jira?.issueKey || 'CLSD-5').trim();
    const res = await api.asUser().requestJira(
      route`/rest/api/3/issue/${issueId}?fields=summary,description,status,priority,issuetype`,
      { headers: { Accept: 'application/json' } }
    );

    if (!res.ok) {
      const errText = await res.text();
      console.error('getIssueContext HTTP error:', res.status, errText);
      return { issueId, warning: `HTTP ${res.status}: ${errText}` };
    }

    const issue = await res.json();
    const fields = issue?.fields || {};

    return {
      issueId: issue?.key || issueId,
      summary: String(fields.summary || ''),
      description: extractAdfText(fields.description).trim(),
      status: String(fields.status?.name || ''),
      priority: String(fields.priority?.name || ''),
      issueType: String(fields.issuetype?.name || '')
    };
  } catch (err) {
    console.error('getIssueContext exception:', err);
    return { issueId: 'CLSD-5', warning: err?.message || 'Unexpected error' };
  }
}

export async function addComment(payload) {
  try {
    console.log('addComment payload keys:', Object.keys(payload || {}));
    const issueId = String(
      payload?.issueId || payload?.context?.jira?.issueKey || 'CLSD-5'
    ).trim();

    const rawComment = payload?.comment;
    const commentText =
      typeof rawComment === 'string'
        ? rawComment.trim()
        : rawComment != null
          ? JSON.stringify(rawComment)
          : '';

    if (!commentText) {
      console.error('addComment missing comment:', { issueId });
      return { error: 'comment is required' };
    }

    console.log('addComment sending to Jira:', {
      issueId,
      length: commentText.length
    });

    const res = await api.asUser().requestJira(
      route`/rest/api/3/issue/${issueId}/comment`,
      {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          body: buildAdfDocument(commentText)
        })
      }
    );

    if (!res.ok) {
      const errText = await res.text();
      console.error('addComment HTTP error:', res.status, errText);
      return { error: `Failed to add comment (${res.status}): ${errText}` };
    }

    const created = await res.json();
    console.log('addComment success:', { issueId, commentId: created.id });
    return {
      status: 'created',
      issueId,
      commentId: created.id
    };
  } catch (err) {
    console.error('addComment exception:', err);
    return { error: err?.message || 'Unexpected error in addComment' };
  }
}

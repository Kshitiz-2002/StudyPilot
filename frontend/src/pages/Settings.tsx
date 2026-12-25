import { type FormEvent, useCallback, useEffect, useState } from "react";
import { type AccessToken, api, messageOf } from "../api";

export function Settings() {
  const [tokens, setTokens] = useState<AccessToken[]>([]);
  const [name, setName] = useState("");
  const [newToken, setNewToken] = useState("");
  const [error, setError] = useState("");

  const load = useCallback(
    () => api.tokens().then(setTokens, (problem) => setError(messageOf(problem))),
    [],
  );
  useEffect(() => void load(), [load]);

  async function create(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      setNewToken((await api.createToken(name)).token);
      setName("");
      await load();
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  async function revoke(token: AccessToken) {
    if (!confirm(`Revoke "${token.name}"? Assistants using it lose access.`)) return;
    try {
      await api.revokeToken(token.id);
      await load();
    } catch (problem) {
      setError(messageOf(problem));
    }
  }

  return (
    <>
      <h1>Settings</h1>
      <h2>Access tokens</h2>
      <p>
        A token lets another AI assistant search your documents and quiz you, over MCP. Its address
        is <code>{window.location.origin}/mcp</code>. Anyone with a token can read your documents.
      </p>
      <form className="row" onSubmit={create}>
        <input
          aria-label="Token name"
          placeholder="For example: my laptop"
          required
          maxLength={100}
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
        <button className="primary">Create token</button>
      </form>
      {error && <p role="alert">{error}</p>}
      {newToken && (
        <p className="new-token">
          Copy this now. It won't be shown again.
          <code>{newToken}</code>
        </p>
      )}
      <ul className="list">
        {tokens.map((token) => (
          <li key={token.id}>
            <div>
              <strong>{token.name}</strong>
              <small>
                {token.last_used_at
                  ? `Last used ${new Date(token.last_used_at).toLocaleString()}`
                  : "Never used"}
              </small>
            </div>
            <button onClick={() => revoke(token)}>Revoke</button>
          </li>
        ))}
      </ul>
    </>
  );
}

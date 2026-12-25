import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { getToken, setToken } from "./api";
import { App } from "./App";

/** Answer each path with a fixed status and body. */
function fakeServer(routes: Record<string, [number, unknown]>) {
  const fetch = vi.fn(async (url: string, _options?: RequestInit) => {
    const [status, body] = routes[url.replace("/api/v1", "")] ?? [404, {}];
    return new Response(JSON.stringify(body), { status });
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

beforeEach(() => sessionStorage.clear());
afterEach(cleanup);

test("logging in shows the documents", async () => {
  fakeServer({
    "/auth/login": [200, { access_token: "abc" }],
    "/documents": [
      200,
      [{ id: 1, title: "RL notes", status: "ready", error: null, page_count: 12 }],
    ],
  });
  render(<App />);
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@b.co" } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: "12345678" } });
  fireEvent.click(screen.getByRole("button", { name: "Log in" }));
  expect(await screen.findByText("RL notes")).toBeTruthy();
  expect(getToken()).toBe("abc");
});

test("a wrong password shows the server's message", async () => {
  fakeServer({ "/auth/login": [401, { error: { message: "Wrong email or password." } }] });
  render(<App />);
  fireEvent.submit(screen.getByRole("button", { name: "Log in" }).closest("form")!);
  expect(await screen.findByText("Wrong email or password.")).toBeTruthy();
});

test("an expired login leads back to the login page", async () => {
  setToken("old");
  fakeServer({ "/documents": [401, {}] });
  render(<App />);
  expect(await screen.findByRole("button", { name: "Log in" })).toBeTruthy();
  expect(getToken()).toBeNull();
});

test("the tutor shows citations, and never turns model output into HTML", async () => {
  setToken("abc");
  const server = fakeServer({
    "/documents": [200, []],
    "/agent": [
      200,
      {
        run_id: 5,
        conversation_id: "c1",
        answer: 'Rewards <img src="https://evil.example/?q=secret"> [RL, p. 3]',
        citations: [{ document_title: "RL", page: 3, snippet: "Agents explore." }],
      },
    ],
  });
  const { container } = render(<App />);
  fireEvent.click(screen.getByRole("button", { name: "Tutor" }));

  for (const question of ["Why explore?", "And then?"]) {
    fireEvent.change(screen.getByLabelText("Message"), { target: { value: question } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));
    await screen.findByText(question);
    await vi.waitFor(() => expect(screen.queryByText("Working on it...")).toBeNull());
  }

  expect(screen.getAllByText("RL, p. 3")).toHaveLength(2);
  expect(container.querySelector("img")).toBeNull();
  // The second message continues the conversation the first one started.
  const bodies = server.mock.calls
    .filter(([url]) => url.endsWith("/agent"))
    .map(([, options]) => JSON.parse(options!.body as string));
  expect(bodies.map((body) => body.conversation_id)).toEqual([null, "c1"]);
});

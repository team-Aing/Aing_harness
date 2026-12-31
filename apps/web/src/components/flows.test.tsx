import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { goTo } from "@/lib/navigate";
import type { PreviewResponse, Repo } from "@/lib/types";
import { analyze, catalog, failure, mockApi, preview, repo } from "@/test/fixtures";
import { HomeView } from "./HomeView";
import { Workspace } from "./Workspace";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("error=sign_in_failed"),
}));
vi.mock("@/lib/navigate", async (original) => ({
  ...(await original<typeof import("@/lib/navigate")>()),
  goTo: vi.fn(),
}));

// jsdom has no modal dialogs.
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function () {
    this.open = true;
  };
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  localStorage.clear();
  sessionStorage.clear();
});

const added: PreviewResponse["files"][number] = {
  path: "a.md",
  status: "added",
  diff: "--- /dev/null\n+++ b/a.md\n@@ -0,0 +1 @@\n+<img src=x>\n",
};
const conflict = { path: "b.md", status: "conflict" as const, diff: "" };

async function start(routes: Parameters<typeof mockApi>[0] = {}, target: Repo = repo) {
  const calls = mockApi({
    "/api/repos": () => [200, { repos: [target], install_url: "https://example.com" }],
    "/api/catalog": () => [200, catalog],
    "/api/analyze": () => [200, analyze],
    "/api/preview": () => [200, preview([added])],
    ...routes,
  });
  const user = userEvent.setup();
  render(<Workspace login="octo" initialRepo="octo/vision" />);
  await screen.findByRole("button", { name: /^확실한 항목만/ });
  const click = (name: string | RegExp, role = "button") =>
    user.click(screen.getByRole(role, { name }));
  return { user, calls, click };
}

const prButton = () => screen.getByRole("button", { name: "PR 만들기" }) as HTMLButtonElement;

describe("workbench", () => {
  it("requires a conflict choice and sends it before creating a PR", async () => {
    const { calls, click } = await start({
      "/api/preview": (body) => {
        const chosen = Object.keys(body.conflict_choices).length > 0;
        return [
          200,
          preview(
            [added, chosen ? { ...conflict, status: "updated" } : conflict],
            chosen ? "d2" : "d1",
          ),
        ];
      },
      "/api/pr": () => [200, { number: 7, url: "javascript:alert(1)", branch: "harness/x" }],
    });
    await click("변경 파일 미리보기");
    await screen.findByText("b.md");
    expect(prButton().disabled).toBe(true);
    screen.getByText("충돌 파일 1개에서 어떻게 할지 골라 주세요.");
    const radios = screen.getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((radio) => radio.checked)).toEqual([false, false]);

    await click("하네스 파일로 바꾸기", "radio");
    await vi.waitFor(() => expect(prButton().disabled).toBe(false));
    await click("PR 만들기");
    await screen.findByText(/PR #7/);
    expect(calls.at(-1)?.body).toMatchObject({
      base_sha: "abc",
      preview_digest: "d2",
      conflict_choices: { "b.md": "replace" },
    });
    expect(screen.queryByRole("link", { name: "GitHub에서 PR 열기" })).toBeNull();
  });

  it("shows diff text as text", async () => {
    const { user, click } = await start();
    await click("변경 파일 미리보기");
    await user.click(await screen.findByText("a.md"));
    const line = await screen.findByText("+<img src=x>");
    expect(line.dataset.kind).toBe("added");
    expect(document.querySelector("img")).toBeNull();
  });

  it("marks the preview stale after the selection changes", async () => {
    const { calls, click } = await start();
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    await click("선택으로 돌아가기");
    await click("모두 해제");
    await click(/^pytorch-training/, "checkbox");
    screen.getByText("선택이 바뀌어서 이전 미리보기는 쓸 수 없어요.");
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    expect(calls.filter((call) => call.path === "/api/preview")).toHaveLength(2);
  });

  it("offers a new preview when the base branch changed", async () => {
    const { calls, click } = await start({ "/api/pr": () => failure(409, "base_changed") });
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    await click("PR 만들기");
    await screen.findByText("그사이 기준 브랜치가 바뀌었어요.");
    expect(prButton().disabled).toBe(true);
    await click("새로 미리보기");
    await vi.waitFor(() => expect(prButton().disabled).toBe(false));
    expect(calls.filter((call) => call.path === "/api/preview")).toHaveLength(2);
  });

  it("returns to sign-in on 401", async () => {
    const { click } = await start({ "/api/preview": () => failure(401, "unauthorized") });
    await click("변경 파일 미리보기");
    await vi.waitFor(() => expect(goTo).toHaveBeenCalledWith("/?error=session_expired"));
  });

  it("explains why a read-only repository cannot get a PR", async () => {
    const { click } = await start({}, { ...repo, can_write: false });
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    expect(prButton().disabled).toBe(true);
    screen.getByText("읽기 전용 저장소라서 PR을 만들 수 없어요.");
  });

  it("selects the strong matches as soon as the analysis arrives", async () => {
    const { click } = await start();
    const box = (name: RegExp) => screen.getByRole("checkbox", { name }) as HTMLInputElement;
    expect(box(/^weight-guard/).checked).toBe(true);
    expect(box(/^pytorch-training/).checked).toBe(true);
    expect(box(/^leakage-checker/).checked).toBe(false);
    await click(/^맞는 항목 모두/);
    expect(box(/^leakage-checker/).checked).toBe(true);
    expect(box(/^nextjs-arch/).checked).toBe(false);
  });

  it("warns about an item that does not fit and lets the folder change", async () => {
    const { calls, click } = await start();
    await click("모두 해제");
    await click(/^nextjs-arch/, "checkbox");
    const card = screen.getByRole("listitem", { name: "nextjs-arch" });
    within(card).getByText("이 저장소에 맞지 않을 수 있어요.");
    await click("web/", "checkbox");
    await click("ml/", "checkbox");
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    expect(calls.at(-1)?.body).toMatchObject({ items: [{ id: "nextjs-arch", units: ["web"] }] });
  });

  it("selects and clears one kind", async () => {
    const { click } = await start();
    const group = within(screen.getByRole("region", { name: "에이전트" }));
    group.getByText("0/1");
    await click("에이전트 모두 고르기");
    group.getByText("1/1");
    await click("에이전트 모두 해제");
    group.getByText("0/1");
  });

  it("sends only the chosen tool and goes back to all", async () => {
    const { calls, click } = await start();
    const chosen = () =>
      (screen.getAllByRole("radio") as HTMLInputElement[]).map((radio) => radio.checked);
    expect(chosen()).toEqual([true, false, false, false]);
    await click("Codex", "radio");
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    expect(calls.at(-1)?.body).toMatchObject({ platforms: ["codex"] });
    await click("선택으로 돌아가기");
    await click("모두 사용", "radio");
    await click("변경 파일 미리보기");
    await vi.waitFor(() =>
      expect(calls.at(-1)?.body).toMatchObject({ platforms: ["claude", "codex", "antigravity"] }),
    );
  });

  it("turns presets on and off, and saves one", async () => {
    const { user, click } = await start();
    const preset = () => screen.getByRole("button", { name: "비전 학습" });
    expect(preset().getAttribute("aria-pressed")).toBe("true");
    await click("비전 학습");
    expect(preset().getAttribute("aria-pressed")).toBe("false");
    screen.getByText("항목을 먼저 골라 주세요.");
    await click("비전 학습");
    screen.getByText("비전 학습 프리셋을 더했어요. 맞지 않는 1개는 건너뛰었어요.");
    await click("지금 선택 저장");
    await user.type(screen.getByLabelText("프리셋 이름"), "mine");
    await click("저장");
    expect(JSON.parse(localStorage.getItem("aing.presets")!)).toEqual([
      { name: "mine", items: ["weight-guard", "pytorch-training"] },
    ]);
    // Both presets hold the same items, so turning one off keeps them.
    await click("mine");
    screen.getByText("다른 프리셋에도 있는 항목은 남겨 뒀어요.");
    await click("mine 지우기");
    expect(screen.queryByRole("button", { name: "mine" })).toBeNull();
  });

  it("ignores a late analysis of a previous branch", async () => {
    let release = () => {};
    const { user, click } = await start({
      "/api/analyze": async (body) => {
        const branch = body.base_branch as string;
        if (branch === "slow") await new Promise<void>((done) => (release = done));
        return [
          200,
          {
            ...analyze,
            base_branch: branch,
            analysis: { ...analyze.analysis, warnings: [branch] },
          },
        ];
      },
    });
    const field = screen.getByLabelText("기준 브랜치");
    for (const branch of ["slow", "next"]) {
      await user.clear(field);
      await user.type(field, branch);
      await click("다시 불러오기");
    }
    await screen.findByText("next");
    release();
    await new Promise((done) => setTimeout(done, 20));
    expect(screen.queryByText("slow")).toBeNull();
  });

  it("does not preview while a typed branch is not loaded", async () => {
    const { user, calls, click } = await start();
    await user.type(screen.getByLabelText("기준 브랜치"), "2");
    screen.getByText("바꾼 기준 브랜치를 먼저 불러와 주세요.");
    await click("변경 파일 미리보기");
    expect(calls.some((call) => call.path === "/api/preview")).toBe(false);
  });

  it("does not resend a PR request whose result is unknown", async () => {
    const { calls, click } = await start({ "/api/pr": () => [500, null] });
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    screen.getByText(
      (_, node) => node?.tagName === "P" && node.textContent === "main 브랜치로 PR을 보내요.",
    );
    await click("PR 만들기");
    await screen.findByText(/PR이 만들어졌는지 확인하지 못했어요/);
    const link = screen.getByRole("link", { name: "GitHub에서 PR 목록 보기" });
    expect(link.getAttribute("href")).toBe("https://github.com/octo/vision/pulls");
    expect(prButton().disabled).toBe(true);
    await click("새로 미리보기");
    await vi.waitFor(() => expect(prButton().disabled).toBe(false));
    expect(calls.filter((call) => call.path === "/api/pr")).toHaveLength(1);
  });

  it("stays in the preview until the PR is created, then focuses the result", async () => {
    let release = () => {};
    const { click } = await start({
      "/api/pr": async () => {
        await new Promise<void>((done) => (release = done));
        return [200, { number: 7, url: "https://example.com/7", branch: "harness/x" }];
      },
    });
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    await click("PR 만들기");
    const back = screen.getByRole("button", { name: "선택으로 돌아가기" }) as HTMLButtonElement;
    expect(back.disabled).toBe(true);
    release();
    await screen.findByText(/PR #7/);
    expect(back.disabled).toBe(false);
    expect(document.activeElement?.textContent).toContain("PR #7");
  });

  it("focuses a PR error and names the blocked path", async () => {
    const { click } = await start({
      "/api/pr": () => [
        400,
        { error: { code: "blocked_path", message: "Cannot write .claude/x", retry_after: null } },
      ],
    });
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    await click("PR 만들기");
    await screen.findByText("Cannot write .claude/x");
    expect(document.activeElement?.textContent).toContain("Cannot write .claude/x");
  });

  it("keeps focus and the open diff when a conflict is resolved", async () => {
    const { click } = await start({
      "/api/preview": (body) => [
        200,
        preview([
          added,
          {
            ...conflict,
            status: Object.keys(body.conflict_choices).length ? "updated" : "conflict",
          },
        ]),
      ],
    });
    await click("변경 파일 미리보기");
    await screen.findByText("b.md");
    screen.getByText(/차이를 보여줄 수 없는 파일/);
    await click("하네스 파일로 바꾸기", "radio");
    await vi.waitFor(() => expect(prButton().disabled).toBe(false));
    expect(document.activeElement).toBe(
      screen.getByRole("radio", { name: "하네스 파일로 바꾸기" }),
    );
    screen.getByText(/차이를 보여줄 수 없는 파일/);
  });

  it("shows that a file kept by an earlier run stays kept", async () => {
    const { click } = await start({
      "/api/preview": () => [200, preview([{ ...conflict, status: "kept" }])],
    });
    await click("변경 파일 미리보기");
    const keep = (await screen.findByRole("radio", { name: "내 파일 유지" })) as HTMLInputElement;
    expect(keep.checked).toBe(true);
  });
});

describe("home", () => {
  it("shows the catalog without signing in and connects GitHub to pick a repository", async () => {
    mockApi({
      "/api/me": () => failure(401, "unauthorized"),
      "/api/catalog": () => [200, catalog],
    });
    const user = userEvent.setup();
    render(<HomeView />);
    await screen.findByRole("checkbox", { name: /^pytorch-training/ });
    screen.getByText("GitHub에 연결하지 못했어요. 다시 시도해 주세요.");
    expect(screen.queryByRole("button", { name: "로그아웃" })).toBeNull();
    expect(goTo).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "저장소 고르기" }));
    expect(goTo).toHaveBeenCalledWith("/api/auth/github");
  });

  it("opens the repository list after connecting GitHub", async () => {
    sessionStorage.setItem("pick-repository", "1");
    mockApi({
      "/api/me": () => [200, { login: "octo", avatar_url: "" }],
      "/api/catalog": () => [200, catalog],
      "/api/repos": () => [200, { repos: [repo], install_url: "https://example.com" }],
    });
    render(<HomeView />);
    await screen.findByRole("dialog", { name: "저장소 고르기" });
    expect(sessionStorage.getItem("pick-repository")).toBeNull();
  });

  it("shows the catalog first, then picks a repository in the dialog", async () => {
    let online = false;
    const other = { ...repo, owner: "acme", name: "shop", can_write: false };
    mockApi({
      "/api/me": () => [200, { login: "octo", avatar_url: "" }],
      "/api/catalog": () => [200, catalog],
      "/api/analyze": () => [200, analyze],
      "/api/repos": () => {
        if (!online) throw new TypeError("offline");
        return [200, { repos: [repo, other], install_url: "https://example.com" }];
      },
    });
    const user = userEvent.setup();
    render(<HomeView />);
    await screen.findByText(/서버에 연결하지 못했어요/);
    online = true;
    await user.click(screen.getByRole("button", { name: "다시 시도" }));
    const box = (await screen.findByRole("checkbox", {
      name: /^pytorch-training/,
    })) as HTMLInputElement;
    expect(box.disabled).toBe(true);

    await user.click(screen.getByRole("button", { name: "저장소 고르기" }));
    const dialog = within(screen.getByRole("dialog", { name: "저장소 고르기" }));
    await user.click(dialog.getByRole("button", { name: /^acme \d/ }));
    dialog.getByText("읽기 전용");
    expect(dialog.queryByRole("button", { name: /octo\/vision/ })).toBeNull();
    await user.click(dialog.getByRole("button", { name: /^전체/ }));
    await user.type(dialog.getByLabelText("저장소 이름 검색"), "zzz");
    dialog.getByText("검색 결과가 없어요. 다른 이름으로 검색해 주세요.");
    await user.clear(dialog.getByLabelText("저장소 이름 검색"));
    await user.click(dialog.getByRole("button", { name: /octo\/vision/ }));

    await screen.findByRole("button", { name: /^확실한 항목만/ });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect((screen.getByLabelText("기준 브랜치") as HTMLInputElement).value).toBe("main");
    expect(window.location.search).toBe("?repo=octo%2Fvision");
  });
});

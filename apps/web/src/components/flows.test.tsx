import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { goTo } from "@/lib/navigate";
import type { PreviewResponse, Repo } from "@/lib/types";
import { analyze, catalog, failure, mockApi, preview, repo } from "@/test/fixtures";
import { HomeView } from "./HomeView";
import { RepoView } from "./RepoView";

vi.mock("next/navigation", () => ({
  useSearchParams: () => new URLSearchParams("error=sign_in_failed"),
}));
vi.mock("@/lib/navigate", async (original) => ({
  ...(await original<typeof import("@/lib/navigate")>()),
  goTo: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
  localStorage.clear();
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
  render(<RepoView owner="octo" name="vision" />);
  await screen.findByRole("button", { name: "확실한 항목만" });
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
    await click("확실한 항목만");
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
    await click("확실한 항목만");
    await click("변경 파일 미리보기");
    await user.click(await screen.findByText("a.md"));
    const line = await screen.findByText("+<img src=x>");
    expect(line.dataset.kind).toBe("added");
    expect(document.querySelector("img")).toBeNull();
  });

  it("marks the preview stale after the selection changes", async () => {
    const { calls, click } = await start();
    await click("확실한 항목만");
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
    await click("확실한 항목만");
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
    await click("확실한 항목만");
    await click("변경 파일 미리보기");
    await vi.waitFor(() => expect(goTo).toHaveBeenCalledWith("/?error=session_expired"));
  });

  it("explains why a read-only repository cannot get a PR", async () => {
    const { click } = await start({}, { ...repo, can_write: false });
    await click("확실한 항목만");
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    expect(prButton().disabled).toBe(true);
    screen.getByText("읽기 전용 저장소라서 PR을 만들 수 없어요.");
  });

  it("warns before adding an item that does not fit", async () => {
    const { user, click } = await start();
    await user.click(screen.getByText("맞지 않는 항목 1개"));
    await click("nextjs-arch 직접 추가");
    screen.getByText(/맞지 않을 수 있어요/);
    await user.selectOptions(screen.getByRole("combobox"), "web");
    await click("그래도 추가");
    const section = screen.getByRole("region", { name: "web/" });
    const box = within(section).getByRole("checkbox") as HTMLInputElement;
    expect(box.checked).toBe(true);
  });

  it("sends only the chosen tool and goes back to both", async () => {
    const { calls, click } = await start();
    const chosen = () =>
      (screen.getAllByRole("radio") as HTMLInputElement[]).map((radio) => radio.checked);
    expect(chosen()).toEqual([true, false, false]);
    await click("Codex", "radio");
    await click("확실한 항목만");
    await click("변경 파일 미리보기");
    await screen.findByText("a.md");
    expect(calls.at(-1)?.body).toMatchObject({ platforms: ["codex"] });
    await click("선택으로 돌아가기");
    await click("모두 사용", "radio");
    await click("변경 파일 미리보기");
    await vi.waitFor(() =>
      expect(calls.at(-1)?.body).toMatchObject({ platforms: ["claude", "codex"] }),
    );
  });

  it("applies and saves presets", async () => {
    const { user, click } = await start();
    await click("비전 학습");
    screen.getByText("비전 학습 프리셋을 더했어요. 맞지 않는 1개는 건너뛰었어요.");
    await user.click(screen.getByText("내 프리셋 0개"));
    await user.type(screen.getByLabelText("프리셋 이름"), "mine");
    await click("지금 선택 저장");
    expect(JSON.parse(localStorage.getItem("aing.presets")!)).toEqual([
      { name: "mine", items: ["weight-guard", "pytorch-training"] },
    ]);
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
    await click("확실한 항목만");
    await user.type(screen.getByLabelText("기준 브랜치"), "2");
    screen.getByText("바꾼 기준 브랜치를 먼저 불러와 주세요.");
    await click("변경 파일 미리보기");
    expect(calls.some((call) => call.path === "/api/preview")).toBe(false);
  });

  it("does not resend a PR request whose result is unknown", async () => {
    const { calls, click } = await start({ "/api/pr": () => [500, null] });
    await click("확실한 항목만");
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
    await click("확실한 항목만");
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
    await click("확실한 항목만");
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
    await click("확실한 항목만");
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
    await click("확실한 항목만");
    await click("변경 파일 미리보기");
    const keep = (await screen.findByRole("radio", { name: "내 파일 유지" })) as HTMLInputElement;
    expect(keep.checked).toBe(true);
  });
});

describe("home", () => {
  it("shows the sign-in view with the error", async () => {
    mockApi({ "/api/me": () => failure(401, "unauthorized") });
    render(<HomeView />);
    await screen.findByRole("link", { name: "GitHub로 로그인" });
    screen.getByText("GitHub 로그인에 실패했어요. 다시 시도해 주세요.");
    expect(goTo).not.toHaveBeenCalled();
  });

  it("searches repositories and offers a retry after a network failure", async () => {
    let online = false;
    mockApi({
      "/api/me": () => [200, { login: "octo", avatar_url: "" }],
      "/api/repos": () => {
        if (!online) throw new TypeError("offline");
        return [
          200,
          { repos: [{ ...repo, can_write: false }], install_url: "https://example.com" },
        ];
      },
    });
    const user = userEvent.setup();
    render(<HomeView />);
    await screen.findByText(/서버에 연결하지 못했어요/);
    online = true;
    await user.click(screen.getByRole("button", { name: "다시 시도" }));
    await screen.findByRole("link", { name: "vision" });
    screen.getByText("읽기 전용");
    await user.type(screen.getByLabelText("저장소 이름 검색"), "zzz");
    screen.getByText("검색 결과가 없어요. 다른 이름으로 검색해 주세요.");
  });
});

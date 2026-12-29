# 실행과 GitHub 연결

필요한 것: [uv](https://docs.astral.sh/uv/), Node.js 20.9 이상, Git

```bash
uv sync
cd apps/web && npm ci
```

## 데모로 실행하기

GitHub App 없이 샘플 저장소로 전체 흐름을 눌러 볼 수 있습니다. 실제 GitHub에는 아무것도 보내지 않습니다. 터미널 두 개에서 각각 실행합니다.

```bash
uv run python tests/demo/server.py
```

```bash
cd apps/web && npm run dev
```

http://localhost:3000 을 엽니다. 데모 서버는 누구나 로그인되므로 외부에 공개하지 마세요.

## 실제 GitHub에 연결하기

1. GitHub의 **Settings > Developer settings > GitHub Apps > New GitHub App**에서 App을 만듭니다.

   | 항목 | 값 |
   | --- | --- |
   | Homepage URL | `http://localhost:3000` |
   | Callback URL | `http://localhost:3000/api/auth/github/callback` |
   | Expire user authorization tokens | 켜기 |
   | Webhook > Active | 끄기 |
   | Repository permissions > Contents | Read and write |
   | Repository permissions > Pull requests | Read and write |
   | Repository permissions > Metadata | Read-only |
   | Where can this GitHub App be installed? | 본인 계정에서만 쓰면 Only on this account, 다른 조직에도 설치하면 Any account |

2. **Generate a new client secret**으로 비밀값을 만듭니다. Private key는 아직 필요 없습니다.
3. App을 사용할 저장소에 설치합니다.
4. `.env.example`을 `.env`로 복사해 채웁니다. 본인의 사용자 ID와 세션 키는 이렇게 얻습니다.

   ```bash
   gh api user -q .id
   uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

5. API와 웹을 각각 실행합니다.

   ```bash
   uv run --env-file .env uvicorn aing_api.main:app --port 8000 --no-access-log
   ```

   ```bash
   cd apps/web && npm run dev
   ```

`--no-access-log`는 로그인 코드가 담긴 콜백 주소가 로그에 남지 않게 합니다. 배포할 때는 `WEB_ORIGIN`을 HTTPS 주소로, 웹 서버의 `API_URL`을 API 주소로 설정하고, GitHub App의 Callback URL도 함께 바꿉니다.

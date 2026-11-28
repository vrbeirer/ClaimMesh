# ClaimMesh Beta

The ZIP contains the Chrome client and the Supabase publishable key. Testers can inspect the client code. The fact-checking pipeline, provider secrets, and Google OAuth client secret stay outside the archive.

1. Configure a Supabase project. Enable email signup and **Confirm email**. Put the following in the **Confirm signup** email template so users can enter the automatically emailed code in the extension. Configure custom SMTP for delivery to external testers. [Supabase email templates](https://supabase.com/docs/guides/auth/auth-email-templates) · [Custom SMTP](https://supabase.com/docs/guides/auth/auth-smtp)

   ```html
   <p>Your ClaimMesh verification code is <strong>{{ .Token }}</strong>.</p>
   ```

   In **Authentication → Email Templates → Reset password**, set the reset email to include the one-time code:

   ```html
   <p>Your ClaimMesh password reset code is <strong>{{ .Token }}</strong>.</p>
   <p>If you did not request a reset, you can ignore this email.</p>
   ```

   Test confirmation and recovery delivery to an approved external test mailbox. The built-in SMTP service is restricted to team addresses.

2. In Google Cloud, create a Web OAuth client with `https://YOUR-PROJECT.supabase.co/auth/v1/callback` as an authorized redirect URI. In Supabase, open **Authentication → Sign In / Providers → Google**, enter the web client ID and secret, and enable the provider. Add the exact extension URL `https://ojljdangibkkjfmdjkabjnhpngefhkjj.chromiumapp.org/supabase` under **URL Configuration → Redirect URLs** and set the Site URL to the live ClaimMesh site. If the Google app is in testing mode, add testers in Google Cloud. The extension offers email sign-in while the Google provider is disabled. [Supabase Google setup](https://supabase.com/docs/guides/auth/social-sign-in/auth-google) · [Redirect URL setup](https://supabase.com/docs/guides/auth/redirect-urls)
3. Set `CLAIMMESH_SUPABASE_URL` and `CLAIMMESH_SUPABASE_PUBLISHABLE_KEY` on the hosted ClaimMesh backend. Set the same variables in your local shell or supply the corresponding build options.

   ```powershell
   python extension/package_beta.py build --origin https://YOUR-DEPLOYED-HOST --auth-origin https://YOUR-PROJECT.supabase.co --auth-key sb_publishable_YOUR_PUBLIC_KEY
   ```

4. Copy the live build from `sendable_extension_file.zip` to `web/public/claimmesh-beta.zip` when publishing an extension update to the website. The ZIP includes installation instructions. Users sign in with Google or create an account with their name, email, and password, then verify their email. A build without `--origin` creates a preview with checks disabled.

The backend validates the Supabase session on each check and rejects unverified users and addresses on the bundled [disposable domain list](https://github.com/disposable-email-domains/disposable-email-domains). Verification confirms access to the mailbox. The name is user-entered and the list covers known disposable domains.

Returning email users use their password. If they enter valid credentials on the signup form, the extension signs them in to the existing account without requesting another confirmation email. An unconfirmed account still needs verification. Signup responses without a session do not disclose whether an account exists or promise that email was sent.

Password recovery contacts Supabase Auth directly. It can run while the ClaimMesh API is waking up. Account eligibility still applies when signing in and checking posts.

The extension allows 3 checks per account each UTC hour by default. Set `CLAIMMESH_BETA_CHECKS_PER_HOUR` to change it. Popup and feed checks count toward the same quota. The counters use `beta-usage.sqlite3` under `CHROMA_PATH`. Use one backend instance with a persistent volume to retain quotas across restarts. The web checker uses its existing endpoint.

## Hosting

Deploy the root `render.yaml` as a Render Blueprint. Enter the provider and Supabase values during setup, then check that the Render URL responds at `/health`. Render Free can spin down when idle. Its temporary filesystem can reset the cache and usage counters.

Import the same GitHub repository in Vercel as a Vite project with root directory `web`. Set the production `VITE_API_ORIGIN` to the Render service's HTTPS origin. Set `WEB_ORIGIN` on Render to the production Vercel site's HTTPS origin. Separate multiple site origins with commas. Verify a web check and an authenticated extension check before distributing the ZIP.

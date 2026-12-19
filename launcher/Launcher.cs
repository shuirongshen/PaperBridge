using System;
using System.Diagnostics;
using System.IO;
using System.Net;
using System.Threading;
using System.Windows.Forms;

namespace PaperTranslatorLauncher
{
    static class Program
    {
        private const string BaseUrl = "http://127.0.0.1:7865";
        private const string HealthUrl = "http://127.0.0.1:7865/api/config";

        [STAThread]
        static void Main()
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            string appDir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
            string pythonExe = Path.Combine(appDir, "runtime", "python", "python.exe");
            string appPy = Path.Combine(appDir, "app.py");
            string homeDir = Path.Combine(appDir, "home");
            string dataDir = Path.Combine(appDir, "data");
            string browserProfile = Path.Combine(dataDir, "browser");
            string logPath = Path.Combine(dataDir, "server.log");

            if (!File.Exists(pythonExe) || !File.Exists(appPy))
            {
                MessageBox.Show(
                    "未找到完整的运行文件，请确认整个压缩包已完整解压后再双击打开。",
                    "论文译读",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error
                );
                return;
            }

            Directory.CreateDirectory(homeDir);
            Directory.CreateDirectory(dataDir);
            Directory.CreateDirectory(Path.Combine(appDir, "output"));

            bool startedServer = false;
            Process serverProc = null;

            if (!IsServerHealthy())
            {
                try
                {
                    var psi = new ProcessStartInfo
                    {
                        FileName = pythonExe,
                        Arguments = "-m uvicorn app:app --host 127.0.0.1 --port 7865",
                        WorkingDirectory = appDir,
                        UseShellExecute = false,
                        CreateNoWindow = true,
                        RedirectStandardOutput = true,
                        RedirectStandardError = true,
                    };

                    psi.EnvironmentVariables["NO_PROXY"] = "127.0.0.1,localhost,0.0.0.0";
                    psi.EnvironmentVariables["no_proxy"] = "127.0.0.1,localhost,0.0.0.0";
                    psi.EnvironmentVariables["USERPROFILE"] = homeDir;
                    psi.EnvironmentVariables["HOME"] = homeDir;
                    psi.EnvironmentVariables["PYTHONUNBUFFERED"] = "1";
                    psi.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
                    psi.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";

                    serverProc = new Process { StartInfo = psi };
                    var logWriter = new StreamWriter(logPath, false, System.Text.Encoding.UTF8) { AutoFlush = true };
                    serverProc.OutputDataReceived += (s, e) => { if (e.Data != null) { try { lock (logWriter) { logWriter.WriteLine(e.Data); } } catch { } } };
                    serverProc.ErrorDataReceived += (s, e) => { if (e.Data != null) { try { lock (logWriter) { logWriter.WriteLine(e.Data); } } catch { } } };

                    serverProc.Start();
                    serverProc.BeginOutputReadLine();
                    serverProc.BeginErrorReadLine();
                    startedServer = true;
                }
                catch (Exception ex)
                {
                    MessageBox.Show(
                        "启动本地服务失败：\n" + ex.Message + "\n\n如果提示缺少 DLL，请先安装微软 VC++ 运行库（vc_redist.x64.exe）。",
                        "论文译读",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return;
                }

                bool ready = false;
                for (int i = 0; i < 60; i++)
                {
                    if (serverProc.HasExited) break;
                    if (IsServerHealthy())
                    {
                        ready = true;
                        break;
                    }
                    Thread.Sleep(400);
                }

                if (!ready)
                {
                    StopProcessTree(serverProc);
                    string detail = "";
                    try { if (File.Exists(logPath)) detail = File.ReadAllText(logPath); } catch { }
                    if (detail.Length > 400) detail = detail.Substring(detail.Length - 400);
                    MessageBox.Show(
                        "程序未能正常启动，请检查是否缺少微软 VC++ 运行库或路径权限问题。\n\n" + detail,
                        "论文译读",
                        MessageBoxButtons.OK,
                        MessageBoxIcon.Error
                    );
                    return;
                }
            }

            Process browserProc = OpenAppWindow(BaseUrl, browserProfile);

            if (startedServer && serverProc != null)
            {
                if (browserProc != null)
                {
                    DateTime launchTime = DateTime.UtcNow;
                    browserProc.WaitForExit();
                    double ranSeconds = (DateTime.UtcNow - launchTime).TotalSeconds;
                    if (ranSeconds < 3.0)
                    {
                        // Browser delegated to existing instance; show tiny minimal close dialog.
                        using (var form = BuildRunningForm(browserProfile))
                        {
                            Application.Run(form);
                        }
                    }
                }
                else
                {
                    using (var form = BuildRunningForm(browserProfile))
                    {
                        Application.Run(form);
                    }
                }
                StopProcessTree(serverProc);
            }
        }

        private static Form BuildRunningForm(string browserProfile)
        {
            var form = new Form
            {
                Text = "论文译读",
                Width = 300,
                Height = 140,
                FormBorderStyle = FormBorderStyle.FixedDialog,
                MaximizeBox = false,
                StartPosition = FormStartPosition.CenterScreen,
                BackColor = System.Drawing.Color.FromArgb(246, 242, 234)
            };
            var label = new Label
            {
                Text = "正在本地运行，关闭此窗口即可退出。",
                Left = 20,
                Top = 22,
                Width = 250,
                Height = 24
            };
            var openBtn = new Button
            {
                Text = "重新打开界面",
                Left = 20,
                Top = 58,
                Width = 115,
                Height = 30
            };
            openBtn.Click += (s, e) => OpenAppWindow(BaseUrl, browserProfile);
            var exitBtn = new Button
            {
                Text = "退出",
                Left = 150,
                Top = 58,
                Width = 110,
                Height = 30
            };
            exitBtn.Click += (s, e) => form.Close();
            form.Controls.Add(label);
            form.Controls.Add(openBtn);
            form.Controls.Add(exitBtn);
            return form;
        }

        private static Process OpenAppWindow(string url, string profileDir)
        {
            string[] candidates = new[]
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Microsoft", "Edge", "Application", "msedge.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Google", "Chrome", "Application", "chrome.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Google", "Chrome", "Application", "chrome.exe"),
            };

            foreach (string exe in candidates)
            {
                if (File.Exists(exe))
                {
                    try
                    {
                        Directory.CreateDirectory(profileDir);
                        var psi = new ProcessStartInfo
                        {
                            FileName = exe,
                            Arguments = "--app=" + url + " --new-window --window-size=1280,840 --no-first-run --no-default-browser-check --user-data-dir=\"" + profileDir + "\"",
                            UseShellExecute = false
                        };
                        return Process.Start(psi);
                    }
                    catch { }
                }
            }

            try
            {
                Process.Start(new ProcessStartInfo { FileName = url, UseShellExecute = true });
            }
            catch { }
            return null;
        }

        private static bool IsServerHealthy()
        {
            try
            {
                var req = (HttpWebRequest)WebRequest.Create(HealthUrl);
                req.Proxy = null;
                req.Timeout = 1200;
                using (var resp = (HttpWebResponse)req.GetResponse())
                {
                    return resp.StatusCode == HttpStatusCode.OK;
                }
            }
            catch
            {
                return false;
            }
        }

        private static void StopProcessTree(Process proc)
        {
            try
            {
                if (proc == null || proc.HasExited) return;
                var psi = new ProcessStartInfo
                {
                    FileName = "taskkill",
                    Arguments = "/T /F /PID " + proc.Id,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };
                using (var killer = Process.Start(psi))
                {
                    if (killer != null) killer.WaitForExit(3000);
                }
            }
            catch { }
        }
    }
}

using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Diagnostics;
using System.Windows.Forms;
[assembly: AssemblyTitle("4Gamers Project Manager")]
[assembly: AssemblyProduct("4Gamers Project Manager")]
[assembly: AssemblyVersion("1.0.0.4")]
class Launcher {
 [STAThread] static void Main(string[] args) {
  try {
   string target=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"4GamersPM","releases","1.0.0-preview.4");
   Directory.CreateDirectory(target);
   using(Stream resource=Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip"))
   using(ZipArchive zip=new ZipArchive(resource,ZipArchiveMode.Read)) {
    foreach(ZipArchiveEntry entry in zip.Entries) {
     string dest=Path.GetFullPath(Path.Combine(target,entry.FullName));
     if(!dest.StartsWith(Path.GetFullPath(target)+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase)) throw new Exception("Caminho inválido no pacote");
     if(entry.FullName.EndsWith("/")) {Directory.CreateDirectory(dest);continue;}
     Directory.CreateDirectory(Path.GetDirectoryName(dest));
     if(!File.Exists(dest)) entry.ExtractToFile(dest);
    }
   }
   if(args.Length>0 && args[0]=="--extract-only") return;
   ProcessStartInfo info=new ProcessStartInfo("powershell.exe","-NoProfile -ExecutionPolicy Bypass -File \""+Path.Combine(target,"scripts","iniciar.ps1")+"\"");
   info.WorkingDirectory=target;info.UseShellExecute=false;info.CreateNoWindow=true;Process.Start(info);
  } catch(Exception ex) {MessageBox.Show(ex.Message,"4Gamers Project Manager");Environment.ExitCode=1;}
 }
}

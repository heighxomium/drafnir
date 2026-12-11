import argparse, base64, hashlib, json, os, re, shutil, subprocess, sys, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
VERSION="0.1.0"
class DrafnirError(Exception):
 def __init__(self,code,message,hint="",candidates=None): super().__init__(message); self.code,self.message,self.hint,self.candidates=code,message,hint,candidates or []
def now(): return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z")
def home(project=False): return Path(os.environ.get("DRAFNIR_HOME",Path.cwd()/".drafnir" if project or os.environ.get("DRAFNIR_PROJECT")=="1" else Path.home()/".drafnir")).expanduser()
def parse_github_repo_url(raw):
 u=(raw or "").strip()
 if not u:return None,"Paste a GitHub repository URL like https://github.com/owner/repo"
 if u.startswith("git@github.com:"):return None,"That is an SSH address. Paste the HTTPS repository URL like https://github.com/owner/repo"
 if any(x in u for x in ("gitlab.com","bitbucket.org","gist.github.com")):return None,"Drafnir only accepts GitHub repository URLs. This looks like a different site."
 if "/tree/" in u:return None,"That is a folder link inside a repo, not the repo itself. Paste the repo link like https://github.com/owner/repo"
 if "/blob/" in u:return None,"That is a file link inside a repo, not the repo itself. Paste the repo link like https://github.com/owner/repo"
 if u.startswith("http://github.com/"):return None,"Use https://, not http://. Paste https://github.com/owner/repo"
 if not u.startswith("https://github.com/"):return (None,"That is a repo name, not a URL. Paste the full GitHub repository URL like https://github.com/owner/repo") if "://" not in u and "/" in u else (None,"Drafnir only accepts GitHub repository URLs like https://github.com/owner/repo")
 u=u.rstrip("/");u=u[:-4] if u.endswith(".git") else u;m=re.fullmatch(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)",u)
 if not m:return (None,"This is a user profile, not a repo. Paste a repo link like https://github.com/owner/repo") if re.fullmatch(r"https://github\.com/[^/]+",u) else (None,"That does not look like a GitHub repository URL. It should be https://github.com/<owner>/<repo>")
 o,r=m.groups();return (o,r,f"https://github.com/{o}/{r}"),None
def parse_skill_md(t):
 d={"frontmatter_name":None,"description":""}
 if t.startswith("---"):
  a=t.splitlines()
  try:end=a.index("---",1)
  except ValueError:end=0
  for line in a[1:end]:
   m=re.match(r"^(name|description):\s*(.*?)\s*$",line)
   if m:d["frontmatter_name" if m[1]=="name" else "description"]=m[2].strip(" '\"")
 return d
def api(path,tok=None):
 req=urllib.request.Request("https://api.github.com"+path,headers={"Accept":"application/vnd.github+json","User-Agent":"drafnir/"+VERSION,**({"Authorization":"Bearer "+tok} if tok else {})})
 try:
  with urllib.request.urlopen(req,timeout=25) as r:
   if not r.geturl().startswith("https://api.github.com/"):raise DrafnirError("NETWORK_ERROR","GitHub redirected to an untrusted host.")
   return json.loads(r.read())
 except urllib.error.HTTPError as e:
  if e.code==404:raise DrafnirError("REPO_NOT_FOUND","I could not find this repository. Is it spelled right, is it private, or is it not created yet?","Check the URL or provide a GitHub token for a private repo.")
  if e.code in (403,429):raise DrafnirError("RATE_LIMITED","GitHub is temporarily limiting requests.","Try again later.")
  raise DrafnirError("NETWORK_ERROR","GitHub could not complete the request.","Check your connection and try again.")
 except (urllib.error.URLError,TimeoutError,json.JSONDecodeError):raise DrafnirError("NETWORK_ERROR","Could not connect to GitHub.","Check your internet connection and try again.")
def token(a):
 t=getattr(a,"token",None) or os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
 if not t:
  try:t=subprocess.run(["gh","auth","token"],capture_output=True,text=True,timeout=2).stdout.strip() or None
  except Exception:pass
 return t
def load(p,d):
 try:return json.loads(p.read_text())
 except Exception:return d
def save(p,d):p.write_text(json.dumps(d,indent=2,sort_keys=True)+"\n")
def get_state(a):
 h=home(a.project);h.mkdir(parents=True,exist_ok=True);return h,h/"sources.json",h/"manifest.json",load(h/"sources.json",{"version":1,"sources":[]}),load(h/"manifest.json",{"version":1,"skills":[]})
def discover(tree,repo):
 out=[];seen={};generic={"skills","data","resources","src","docs","examples","templates"}
 for x in sorted(tree,key=lambda z:z.get("path","")):
  p=x.get("path","");parts=PurePosixPath(p).parts
  if x.get("type")!="blob" or not parts or parts[-1].lower()!="skill.md" or ".." in parts or p.startswith("/"):continue
  n=repo if len(parts)==1 else parts[-2]
  if len(parts)>1 and n.lower() in generic:continue
  seen[n]=seen.get(n,0)+1;out.append({"skill":n if seen[n]==1 else f"{n}__{seen[n]}","folder_name":n,"source_path":p,"folder":"/".join(parts[:-1]),"status":"active","warnings":["Root SKILL.md uses the repository name."] if len(parts)==1 else []})
 return out
def scan(s,tok,ref=None):
 o,r=s["owner"],s["repo"];info=api(f"/repos/{o}/{r}",tok);ref=ref or s.get("ref") or info.get("default_branch") or "main";sha=api(f"/repos/{o}/{r}/commits/{urllib.parse.quote(ref,safe='')}",tok)["sha"];tree=api(f"/repos/{o}/{r}/git/trees/{sha}?recursive=1",tok).get("tree",[]);rows=discover(tree,r)
 if not rows:raise DrafnirError("NO_SKILLS","I found the repo, but I did not find any SKILL.md files.")
 for x in rows:
  b=next(z for z in tree if z.get("path")==x["source_path"]);content=base64.b64decode(api(f"/repos/{o}/{r}/git/blobs/{b['sha']}",tok)["content"]).decode(errors="replace");meta=parse_skill_md(content)
  x.update(meta);x.update({"source_url":s["source_url"],"source_repo":o+"/"+r,"commit_sha":sha,"ref":ref,"description":meta["description"],"sha256":{"SKILL.md":hashlib.sha256(content.encode()).hexdigest()}})
  if x["frontmatter_name"] and x["frontmatter_name"]!=x["folder_name"]:x["warnings"].append("Frontmatter name differs; folder name remains canonical.")
 s.update({"ref":ref,"commit_sha":sha,"last_synced_at":now()});return rows,tree
def resolve(name,skills,source=None):
 active=[x for x in skills if x.get("status","active")=="active"]
 if source:active=[x for x in active if source in (x.get("source_url"),x.get("source_repo"))]
 matches=[x for x in active if x["skill"]==name] or [x for x in active if x.get("frontmatter_name")==name] or [x for x in active if x["skill"].startswith(name)]
 if len(matches)>1:raise DrafnirError("AMBIGUOUS_SKILL",f"More than one skill matches '{name}'. Specify --source.","Use an exact skill name.",[x["skill"]+" from "+x["source_repo"] for x in matches])
 if not matches:raise DrafnirError("SKILL_NOT_FOUND",f"I could not find the skill '{name}'.","Run drafnir list to see available skills.",[x["skill"] for x in active])
 return matches[0]
def provenance(x):return {k:x.get(k) for k in ("skill","source_repo","source_url","source_path","commit_sha")}
def fetch_skill(x,tree,tok,h,force=False):
 folder=x["folder"].rstrip("/");files=[z for z in tree if z.get("type")=="blob" and (z["path"]==x["source_path"] or z["path"].startswith(folder+"/"))]
 if sum(z.get("size",0) for z in files)>10*1024*1024 and not force:raise DrafnirError("TOO_LARGE","This skill is larger than 10 MB.","Retry with --force after reviewing the source.")
 dest=h/"skills"/x["skill"];dest.mkdir(parents=True,exist_ok=True);names=[];hashes={};o,r=x["source_repo"].split("/",1)
 for z in files:
  p=z["path"]
  if ".." in PurePosixPath(p).parts:continue
  rel="SKILL.md" if p==x["source_path"] else p[len(folder)+1:]
  if ".." in PurePosixPath(rel).parts:continue
  raw=base64.b64decode(api(f"/repos/{o}/{r}/git/blobs/{z['sha']}",tok).get("content",""));target=dest/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw);names.append(rel);hashes[rel]=hashlib.sha256(raw).hexdigest()
 x.update({"downloaded":True,"fetched_at":now(),"files":sorted(names),"sha256_files":hashes,"local_path":str(dest/"SKILL.md")});return dest,files

def parser():
 p=argparse.ArgumentParser(prog="drafnir",description="GitHub skill picker. Only accepts GitHub repository URLs."); p.add_argument("--ai","-ai",action="store_true");p.add_argument("--project",action="store_true");p.add_argument("--version",action="store_true")
 s=p.add_subparsers(dest="command")
 q=s.add_parser("add-source");q.add_argument("url");q.add_argument("--ref");q.add_argument("--token");q.add_argument("--force",action="store_true")
 q=s.add_parser("list");q.add_argument("--sync",action="store_true");q.add_argument("--chat",action="store_true")
 q=s.add_parser("sync");q.add_argument("--ref");q.add_argument("--token")
 for c in ("get","use"):
  q=s.add_parser(c);q.add_argument("skill");q.add_argument("--source");q.add_argument("--token");q.add_argument("--force",action="store_true")
 q=s.add_parser("run");q.add_argument("--skill",required=True);q.add_argument("--target",required=True);q.add_argument("--task",default="");q.add_argument("--source");q.add_argument("--sync",action="store_true");q.add_argument("--agent");q.add_argument("--copy-to");q.add_argument("--token");q.add_argument("--force",action="store_true")
 q=s.add_parser("edit");q.add_argument("target");q.add_argument("with_skill");q.add_argument("--task",default="");q.add_argument("--source");q.add_argument("--token");q.add_argument("--force",action="store_true")
 s.add_parser("status");q=s.add_parser("remove-source");q.add_argument("url");q.add_argument("--force",action="store_true");s.add_parser("prune");s.add_parser("chat-prompt");return p
def main(argv=None):
 argv=list(sys.argv[1:] if argv is None else argv)
 manual="--manual" in argv or "-m" in argv
 # AI mode is the default; the explicit AI spellings remain supported.
 ai=not manual or "--ai" in argv or "-ai" in argv
 argv=[x for x in argv if x not in ("--ai","-ai","--manual","-m")]
 if argv and argv[0]=="ai":argv.pop(0)
 cmd=argv[0] if argv else "help"
 if "--help" in argv or "-h" in argv or cmd=="help":
  text="Usage: drafnir [--ai|--manual] <command>\nAI mode (default): drafnir list\nHuman mode: drafnir --manual list (or drafnir -m list)\nAdd a source: drafnir add-source <GitHub repository URL>\nExample: drafnir add-source https://github.com/owner/repo\nDrafnir only accepts GitHub repository URLs. Commands: list, sync, get, use, run, edit, status, remove-source, prune, chat-prompt."
  if ai:print(json.dumps({"ok":True,"drafnir_version":VERSION,"schema_version":1,"command":"help","data":{"help":text}},sort_keys=True))
  else:print(text)
  return 0
 if "--version" in argv:
  if ai:print(json.dumps({"ok":True,"drafnir_version":VERSION,"schema_version":1,"command":"version","data":{"version":VERSION}},sort_keys=True))
  else:print(VERSION)
  return 0
 try:
  a=parser().parse_args(argv); cmd=a.command or "help"
  h,sp,mp,srcdata,manifest=get_state(a); sources=srcdata["sources"]; skills=manifest["skills"]; tok=token(a); data={}; prov={}
  if cmd=="add-source":
   parsed,err=parse_github_repo_url(a.url)
   if err:raise DrafnirError("NOT_GITHUB_URL",err,"Paste the full GitHub repository URL.")
   o,r,url=parsed;s=next((x for x in sources if x["source_url"]==url),{"source_url":url,"owner":o,"repo":r,"added_at":now()})
   rows,_=scan(s,tok,a.ref); sources[:]=[x for x in sources if x["source_url"]!=url]+[s]; skills[:]=[x for x in skills if x.get("source_url")!=url]+rows
   data={"source_url":url,"owner":o,"repo":r,"commit_sha":s["commit_sha"],"skills_found":len(rows),"skills":[{k:x.get(k) for k in ("skill","description","source_path")} for x in rows]};prov={"source_repo":o+"/"+r,"source_url":url,"commit_sha":s["commit_sha"]}
  elif cmd in ("sync",) or cmd=="list" and a.sync:
   if not sources:raise DrafnirError("NO_SOURCE","No skill source has been saved.","Add one with drafnir add-source <GitHub repository URL>.")
   old={x["skill"]:x for x in skills}; new=[];diff=[]
   for s in sources:
    rows,_=scan(s,tok,getattr(a,"ref",None)); names={x["skill"] for x in rows}
    for x in rows:
     prev=old.get(x["skill"])
     if not prev:diff.append({"type":"new","skill":x["skill"],"source_path":x["source_path"]})
     elif prev.get("sha256")!=x.get("sha256"):diff.append({"type":"changed","skill":x["skill"],"source_path":x["source_path"]})
     if prev and prev.get("downloaded"):x.update({k:prev[k] for k in ("downloaded","fetched_at","files","sha256_files","local_path") if k in prev})
     new.append(x)
    for x in skills:
     if x.get("source_url")==s["source_url"] and x["skill"] not in names:x["status"]="removed";new.append(x);diff.append({"type":"removed","skill":x["skill"],"source_path":x["source_path"]})
   skills[:]=new;data={"changes":diff,"sources_synced":len(sources)}
  elif cmd=="list":
   if not sources:raise DrafnirError("NO_SOURCE","No skill source yet. Add one with: drafnir add-source https://github.com/owner/repo")
   ordered=sorted((x for x in skills if x.get("status","active")=="active"),key=lambda x:x["skill"])
   data={"skills":[{k:x.get(k) for k in ("skill","description","source_path","downloaded","source_repo","commit_sha")} for x in ordered]}
   if a.chat:
    print("\n".join(f"- **{x['skill']}**: {x.get('description','')}" for x in ordered));return 0
  elif cmd=="status":data={"sources":sources,"last_synced_at":max((x.get("last_synced_at","") for x in sources),default=None),"skill_count":len([x for x in skills if x.get("status","active")=="active"]),"downloaded_count":sum(bool(x.get("downloaded")) for x in skills),"storage_path":str(h),"version":VERSION}
  elif cmd in ("get","use","run","edit"):
   if cmd=="run":name,target,task,source=a.skill,a.target,a.task,a.source
   elif cmd=="edit":name,target,task,source=a.with_skill,a.target,a.task,a.source
   else:name,target,task,source=a.skill,None,"",a.source
   if not sources:raise DrafnirError("NO_SOURCE","No skill source has been saved.","Add a source URL first.")
   if cmd in ("run","edit") and not target:raise DrafnirError("MISSING_TARGET","A target file is required.")
   if cmd in ("run","edit") and not task and ai:raise DrafnirError("MISSING_TASK","A task is required in AI mode.","Pass --task \"what to change\".")
   if cmd=="edit" and not task and not ai:task=input(f"What do you want to change in {target}? ").strip()
   x=resolve(name,skills,source); s=next(z for z in sources if z["source_url"]==x["source_url"])
   tree=api(f"/repos/{s['owner']}/{s['repo']}/git/trees/{x['commit_sha']}?recursive=1",tok).get("tree",[])
   dest,files=fetch_skill(x,tree,tok,h,getattr(a,"force",False))
   if getattr(a,"copy_to",None) or getattr(a,"agent",None):
    where=a.copy_to or {"codex":".agents/skills","claude":".claude/skills","deepseek":".dsh/skills"}.get(a.agent)
    if where:
     targetdir=Path(where)/x["skill"];shutil.copytree(dest,targetdir,dirs_exist_ok=True);dest=targetdir
   prov=provenance(x);scripts=[z["path"] for z in files if "/scripts/" in z.get("path","")]
   if cmd in ("run","edit"):
    instruction=f"Read {dest/'SKILL.md'}, then edit {target} to {task}. Do not use any other skill."
    data={"skill_path":str(dest),"read_this_file":str(dest/"SKILL.md"),"instruction":instruction,"target":target,"task":task,"scripts":scripts}
   else:data={"skill":x["skill"],"read_this_file":str(dest/"SKILL.md"),"local_path":str(dest),"files":x.get("files",[]),"scripts":scripts}
  elif cmd=="remove-source":
   parsed,err=parse_github_repo_url(a.url)
   if err:raise DrafnirError("NOT_GITHUB_URL",err)
   url=parsed[2]
   if not a.force:raise DrafnirError("NEEDS_CONFIRMATION","Confirm removal with --force.","Downloaded skills will be kept.")
   sources[:]=[s for s in sources if s["source_url"]!=url]
   for x in skills:
    if x.get("source_url")==url:x["status"]="orphaned"
   data={"removed_source":url,"downloaded_skills_kept":True}
  elif cmd=="prune":
   active={x["skill"] for x in skills if x.get("status")=="active"}; removed=[]
   for d in (h/"skills").glob("*") if (h/"skills").exists() else []:
    if d.name not in active:shutil.rmtree(d);removed.append(d.name)
   skills[:]=[x for x in skills if x.get("status")=="active"];data={"removed_skills":sorted(removed)}
  elif cmd=="chat-prompt":
   data={"prompt":"Use drafnir --ai for machine-readable JSON. If there is no saved source, ask the user for a GitHub repository URL; never invent one. Use drafnir --ai list, then drafnir --ai get <skill>. Read the returned read_this_file and follow the skill. Do not execute scripts without explicit permission. Report provenance."}
  save(sp,srcdata);save(mp,manifest)
  response={"ok":True,"drafnir_version":VERSION,"schema_version":1,"command":cmd,"data":data,"provenance":prov}
  if ai:print(json.dumps(response,sort_keys=True))
  elif cmd=="add-source":
   print(f"Checking {data['source_url']}...\n\nFound {len(data['skills'])} skills:\n")
   for i,x in enumerate(data["skills"],1):print(f"{i}. {x['skill']} - {x.get('description') or ''}\n   From: {x['source_path']}")
   print("\nDone. Saved as your skill source.\n\nNext, try:\n  drafnir list\n  drafnir use <skill>")
  elif cmd in ("get","use"):print(f"Fetched: {prov['skill']} from {prov['source_repo']}@{prov['commit_sha']}\nSource path: {prov['source_path']}\nLocal path: {data['read_this_file']}\nScripts (not run): {', '.join(data['scripts']) or 'none'}")
  elif cmd in ("run","edit"):print(data["instruction"]+f"\nFetched: {prov['skill']} from {prov['source_repo']}@{prov['commit_sha']}\nSource path: {prov['source_path']}")
  elif cmd=="list":
   for x in data["skills"]:print(f"{x['skill']} - {x['description'] or ''}\n  From: {x['source_path']}\n  Downloaded: {bool(x['downloaded'])}")
  else:print(json.dumps(data,indent=2))
  return 0
 except DrafnirError as e:
  response={"ok":False,"drafnir_version":VERSION,"schema_version":1,"command":cmd,"error":{"code":e.code,"message":e.message,"hint":e.hint,"candidates":e.candidates}}
  if ai:print(json.dumps(response,sort_keys=True))
  else:print(e.message+("\n"+e.hint if e.hint else ""),file=sys.stderr)
  return 1
 except (OSError,ValueError,KeyError,StopIteration) as e:
  msg="Something went wrong while using Drafnir. Check your files and connection, then try again."
  if ai:print(json.dumps({"ok":False,"drafnir_version":VERSION,"schema_version":1,"command":cmd,"error":{"code":"UNKNOWN_ERROR","message":msg,"hint":"","candidates":[]}},sort_keys=True))
  else:print(msg,file=sys.stderr)
  return 1
if __name__=="__main__":sys.exit(main())

local Tasks, App, View, Develop, Files, Paths = import "LrTasks", import "LrApplication", import "LrApplicationView", import "LrDevelopController", import "LrFileUtils", import "LrPathUtils"
local home = Paths.getStandardFilePath("home")
local project = home.."/ForthTap-QE-Lab/catalog/"
local allowedCatalog = project .. "Verification-QA.lrcat"
local fixtures = home.."/ForthTap-QE-Lab/fixtures/"
local request, response = project .. "qe.request", project .. "qe.response"
local deadline = os.time() + 1800
local active = false
local allBaseline = nil

local function file(p)
  local f = io.open(p,"rb")
  if not f then return nil end
  local s=f:read("*a"); f:close(); return s
end

local function atomicResponse(s)
  local f=assert(io.open(response,"wb"))
  assert(f:write(s)); f:close()
end

local function guard()
  assert(os.time()<deadline,"test limit reached")
  local c=assert(App.activeCatalog())
  assert(c:getPath()==allowedCatalog,"not Verification-QA.lrcat")
  local p, size={},0
  for _, photo in ipairs(c:getAllPhotos()) do
    local path=photo:getRawMetadata("path")
    local i=tonumber(path:match("/Bulk%-(%d%d%d)%.jpg$") or "")
    assert(i and i<121 and not p[i] and path==fixtures..string.format("Bulk-%03d.jpg",i),"unapproved photo in test catalog")
    p[i]=photo; size=size+1
  end
  assert(size==121,"unexpected synthetic catalog size")
  return c,p
end

local function enc(x,seen)
  local t=type(x)
  if t=="string" then return string.format("%q",x) end
  if t=="number" then return string.format("%.10g",x) end
  if t=="boolean" or t=="nil" then return tostring(x) end
  assert(t=="table","unsupported Develop value: "..t)
  seen=seen or {}; assert(not seen[x],"recursive develop setting");seen[x]=true
  local rows={}
  for k,v in pairs(x) do rows[#rows+1]=enc(k,seen).."="..enc(v,seen) end
  table.sort(rows);seen[x]=nil
  return "{"..table.concat(rows,",").."}"
end

-- Read only. Retain the full settings of every other photo in the comparison.
local fields={Q1="Exposure2012",Q2="IncrementalTemperature",Q3="IncrementalTint",Q4="CropAngle"}
local function snapshot(q)
 local c,p=guard()
 assert(View.getCurrentModuleName()=="develop","Switch to Develop")
 local target=c:getTargetPhoto()
 assert(target and #c:getTargetPhotos()==1,"Select one photo")
 local rows={}
 local value,index
 local detail=""
 for i=0,120 do
  local s=p[i]:getDevelopSettings()
  if target==p[i] then
   index=i
   if fields[q] then
    value=s[fields[q]]
    s[fields[q]]=nil
    if q=="Q4" then
     local geometry={}
     for _,k in ipairs({"CropLeft","CropRight","CropTop","CropBottom","HasCrop"}) do
       if k~="HasCrop" then assert(type(s[k])=="number","Missing crop coordinate: "..k) end
       geometry[k]=s[k]
       s[k]=nil
     end
     -- Preserve the distinct nil sentinel when the Adobe SDK omits this field.
     -- UI lock must be checked separately before and after each run.
     detail="\t"..enc(geometry).."\t"..enc(s.CropConstrainAspectRatio)
    end
   elseif q=="Q5" then
    local groups=s.MaskGroupBasedCorrections
    assert(groups and #groups==1,"Exactly one mask required")
    value=groups[1].LocalExposure2012
    groups[1].LocalExposure2012=nil
   else value=0 end
  end
  rows[#rows+1]=enc(s)
 end
 assert(index and type(value)=="number","Missing field")
 return tostring(index).."\t"..string.format("%.10g",value)..detail.."\n"..table.concat(rows,"\n")
end
Tasks.startAsyncTask(function()
 if _G.qeRunning then return end
 _G.qeRunning=true
 local last=""
 while os.time()<deadline and App.activeCatalog():getPath()==allowedCatalog do
  local id,q=(file(request) or ""):match("^(%x+) (Q[1-6])")
  if id and id~=last then
   last=id
   local ok,result=Tasks.pcall(function() return snapshot(q) end)
   local s=id.."\t"..(ok and "ok" or "error").."\t"..tostring(result)
   atomicResponse(s.."\nEND-"..id)
  end
  Tasks.sleep(0.10)
 end
 _G.qeRunning=false
end)

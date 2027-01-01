"""Strict full text protobuf parser for the exact pinned Siso REAPI ActionResult.
Source: Chromium build 59d84e3b054313652b74928f5a9c550f4a951723,
remote-apis/build/bazel/remote/execution/v2/remote_execution.proto
SHA256 87d6e11fa9ff4273abf00affbe7ddeeca04d90445c7b64b9f4ef59da4f006670.
Full field rosters for all reachable messages, with official standard WKT descriptors.
Unknown fields, duplicate singular fields, invalid syntax, trailing text are rejected.
"""
import hashlib,os,re,sys,urllib.request,zipfile
from pathlib import Path,PurePosixPath
WHEEL_URL='https://files.pythonhosted.org/packages/57/bf/2086963c69bdac3d7cff1cc7ff79b8ce5ea0bec6797a017e1be338a46248/protobuf-6.33.5-py3-none-any.whl'
WHEEL_SHA='69915a973dd0f60f31a08b8318b73eab2bd6a392c79184b3612226b0a3f8ec02'
SCHEMA_SHA='87d6e11fa9ff4273abf00affbe7ddeeca04d90445c7b64b9f4ef59da4f006670'
def require(ok,msg):
 if not ok:raise ValueError(msg)
def load_pinned_runtime(root,wheel=None):
 root=Path(root);root.mkdir(exist_ok=False)
 p=root/'protobuf.whl'
 if wheel is None:
  with urllib.request.urlopen(WHEEL_URL,timeout=45) as r:
   b=r.read(170688)
 else:b=Path(wheel).read_bytes()
 require(len(b)==170687 and hashlib.sha256(b).hexdigest()==WHEEL_SHA,'official protobuf wheel hash/size differs')
 p.write_bytes(b);site=root/'site';site.mkdir()
 with zipfile.ZipFile(p) as z:
  seen=set()
  for i in z.infolist():
   n=PurePosixPath(i.filename);require(not n.is_absolute() and '..' not in n.parts and i.filename not in seen and not ((i.external_attr>>16)&0o170000)==0o120000,'unsafe pinned wheel entry')
   seen.add(i.filename);q=site.joinpath(*n.parts)
   if i.is_dir():q.mkdir(parents=True,exist_ok=True)
   else:q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.read(i))
 os.environ['PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION']='python'
 require(not any(k=='google.protobuf' or k.startswith('google.protobuf.') for k in sys.modules),'protobuf runtime already imported')
 sys.path.insert(0,str(site))
 import google.protobuf
 require(google.protobuf.__version__=='6.33.5' and Path(google.protobuf.__file__).resolve().is_relative_to(site.resolve()),'wrong pinned protobuf runtime')
 return make_parser()
def make_parser():
 from google.protobuf import descriptor_pb2,descriptor_pool,message_factory,text_format,any_pb2,timestamp_pb2,duration_pb2,wrappers_pb2
 F=descriptor_pb2.FieldDescriptorProto
 pkg='build.bazel.remote.execution.v2';wkt='google.protobuf.'
 f=descriptor_pb2.FileDescriptorProto(name='sandium_pinned_reapi_action_result.proto',package=pkg,syntax='proto3')
 f.dependency.extend(('google/protobuf/any.proto','google/protobuf/timestamp.proto','google/protobuf/duration.proto','google/protobuf/wrappers.proto'))
 def add(name,items):
  msg=f.message_type.add(name=name)
  for n,num,t,*rep in items:
   field=msg.field.add(name=n,number=num,label=F.LABEL_REPEATED if rep and rep[0] else F.LABEL_OPTIONAL)
   kind={'string':F.TYPE_STRING,'int32':F.TYPE_INT32,'int64':F.TYPE_INT64,'bool':F.TYPE_BOOL,'bytes':F.TYPE_BYTES}.get(t)
   if kind is None:
    field.type=F.TYPE_MESSAGE;field.type_name='.'+(t if t.startswith(wkt) else pkg+'.'+t)
   else:field.type=kind
 add('Digest',[('hash',1,'string'),('size_bytes',2,'int64')])
 add('NodeProperty',[('name',1,'string'),('value',2,'string')])
 add('NodeProperties',[('properties',1,'NodeProperty',True),('mtime',2,wkt+'Timestamp'),('unix_mode',3,wkt+'UInt32Value')])
 add('OutputFile',[('path',1,'string'),('digest',2,'Digest'),('is_executable',4,'bool'),('contents',5,'bytes'),('node_properties',7,'NodeProperties')])
 add('OutputDirectory',[('path',1,'string'),('tree_digest',3,'Digest'),('is_topologically_sorted',4,'bool'),('root_directory_digest',5,'Digest')])
 add('OutputSymlink',[('path',1,'string'),('target',2,'string'),('node_properties',4,'NodeProperties')])
 add('ExecutedActionMetadata',[('worker',1,'string'),('queued_timestamp',2,wkt+'Timestamp'),('worker_start_timestamp',3,wkt+'Timestamp'),('worker_completed_timestamp',4,wkt+'Timestamp'),('input_fetch_start_timestamp',5,wkt+'Timestamp'),('input_fetch_completed_timestamp',6,wkt+'Timestamp'),('execution_start_timestamp',7,wkt+'Timestamp'),('execution_completed_timestamp',8,wkt+'Timestamp'),('output_upload_start_timestamp',9,wkt+'Timestamp'),('output_upload_completed_timestamp',10,wkt+'Timestamp'),('auxiliary_metadata',11,wkt+'Any',True),('virtual_execution_duration',12,wkt+'Duration')])
 add('ActionResult',[('output_files',2,'OutputFile',True),('output_directories',3,'OutputDirectory',True),('exit_code',4,'int32'),('stdout_raw',5,'bytes'),('stdout_digest',6,'Digest'),('stderr_raw',7,'bytes'),('stderr_digest',8,'Digest'),('execution_metadata',9,'ExecutedActionMetadata'),('output_file_symlinks',10,'OutputSymlink',True),('output_directory_symlinks',11,'OutputSymlink',True),('output_symlinks',12,'OutputSymlink',True)])
 pool=descriptor_pool.DescriptorPool()
 for m in (any_pb2,timestamp_pb2,duration_pb2,wrappers_pb2):pool.AddSerializedFile(m.DESCRIPTOR.serialized_pb)
 pool.Add(f)
 cls=message_factory.GetMessageClass(pool.FindMessageTypeByName(pkg+'.ActionResult'))
 def parse(raw):
  require(0<len(raw)<=4*1024**2,'bounded complete ActionResult text required')
  msg=cls()
  try:text_format.Parse(raw.decode('utf-8',errors='strict'),msg,allow_unknown_field=False,allow_unknown_extension=False,allow_field_number=False,descriptor_pool=pool)
  except (UnicodeError,text_format.ParseError,ValueError,TypeError) as e:
   raise ValueError('strict pinned REAPI ActionResult protobuf text parse failed') from None
  require(bool(msg.output_files),'empty ActionResult output file roster')
  require(not any((msg.output_directories,msg.output_file_symlinks,msg.output_directory_symlinks,msg.output_symlinks)),'unexpected ActionResult alternate output types')
  # No opaque metadata, stdout/stderr or inline contents is printed or converted.
  result={'exitCode':msg.exit_code,'outputFiles':[]}
  for row in msg.output_files:
   require(row.HasField('digest'),'remote output missing exact digest')
   if row.contents:require(len(row.contents)==row.digest.size_bytes and hashlib.sha256(row.contents).hexdigest()==row.digest.hash,'inline output content/digest mismatch')
   result['outputFiles'].append({'path':row.path,'digest':{'hash':row.digest.hash,'sizeBytes':row.digest.size_bytes},'isExecutable':row.is_executable})
  return result
 return parse

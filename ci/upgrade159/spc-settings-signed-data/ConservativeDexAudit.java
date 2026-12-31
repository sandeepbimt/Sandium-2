import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.*;
import java.util.zip.*;
import org.jf.dexlib2.*;
import org.jf.dexlib2.dexbacked.*;
import org.jf.dexlib2.iface.*;
import org.jf.dexlib2.iface.instruction.*;
import org.jf.dexlib2.iface.instruction.formats.*;
import org.jf.dexlib2.iface.reference.*;
import org.jf.dexlib2.iface.value.*;
import org.jf.dexlib2.immutable.*;
import org.jf.dexlib2.immutable.instruction.*;
import org.jf.dexlib2.immutable.reference.*;
import org.jf.dexlib2.immutable.value.*;

/** Direct, deliberately conservative same-descriptor DEX equivalence; NOT transitive equivalence. */
class ConservativeDexAudit {
  static class Unsupported extends RuntimeException { Unsupported(String x){super(x);} }
  static void require(boolean v,String m){if(!v)throw new IllegalArgumentException(m);}
  // Unambiguous, length-prefixed sequence of exact UTF-16 strings hashed as UTF-16BE.
  static class Canon {
    StringBuilder s=new StringBuilder();
    void add(Object value){String v=value==null?null:value.toString();if(v==null)s.append("-1:");else s.append(v.length()).append(':').append(v);}
    String hash()throws Exception{MessageDigest d=MessageDigest.getInstance("SHA-256");for(int i=0;i<s.length();i++){char v=s.charAt(i);d.update((byte)(v>>>8));d.update((byte)v);}return HexFormat.of().formatHex(d.digest());}
  }
  static String methodKey(MethodReference m) {
    StringBuilder b=new StringBuilder(m.getDefiningClass()+"->"+m.getName()+"(");
    for(CharSequence p:m.getParameterTypes())b.append(p);
    return b.append(")").append(m.getReturnType()).toString();
  }
  static String fieldKey(FieldReference f){return f.getDefiningClass()+"->"+f.getName()+":"+f.getType();}
  static void ref(Canon c,Reference r){
    try{r.validateReference();}catch(Reference.InvalidReferenceException e){throw new Unsupported("invalid-reference");}
    if(r instanceof StringReference x){c.add("string");c.add(x.getString());}
    else if(r instanceof TypeReference x){c.add("type");c.add(x.getType());}
    else if(r instanceof FieldReference x){c.add("field");c.add(fieldKey(x));}
    else if(r instanceof MethodReference x){c.add("method");c.add(methodKey(x));}
    else if(r instanceof MethodProtoReference x){c.add("proto");c.add(x.getParameterTypes().size());for(CharSequence p:x.getParameterTypes())c.add(p);c.add(x.getReturnType());}
    else throw new Unsupported("unsupported-reference");
  }
  static void encoded(Canon c,EncodedValue v,int depth)throws Exception{
    if(depth>32)throw new Unsupported("deep-value");
    if(v==null){c.add("no-initial-value");return;}
    c.add(v.getValueType());
    if(v instanceof BooleanEncodedValue x)c.add(x.getValue());
    else if(v instanceof ByteEncodedValue x)c.add(x.getValue());
    else if(v instanceof ShortEncodedValue x)c.add(x.getValue());
    else if(v instanceof CharEncodedValue x)c.add((int)x.getValue());
    else if(v instanceof IntEncodedValue x)c.add(x.getValue());
    else if(v instanceof LongEncodedValue x)c.add(x.getValue());
    else if(v instanceof FloatEncodedValue x)c.add(Float.floatToRawIntBits(x.getValue()));
    else if(v instanceof DoubleEncodedValue x)c.add(Double.doubleToRawLongBits(x.getValue()));
    else if(v instanceof StringEncodedValue x)c.add(x.getValue());
    else if(v instanceof TypeEncodedValue x)c.add(x.getValue());
    else if(v instanceof FieldEncodedValue x)ref(c,x.getValue());
    else if(v instanceof MethodEncodedValue x)ref(c,x.getValue());
    else if(v instanceof EnumEncodedValue x)ref(c,x.getValue());
    else if(v instanceof MethodTypeEncodedValue x)ref(c,x.getValue());
    else if(v instanceof ArrayEncodedValue x){c.add(x.getValue().size());for(EncodedValue y:x.getValue())encoded(c,y,depth+1);}
    else if(v instanceof AnnotationEncodedValue x){c.add(x.getType());elements(c,x.getElements(),depth+1);}
    else if(v instanceof NullEncodedValue)c.add("null");
    else throw new Unsupported("unsupported-encoded-value");
  }
  static void elements(Canon c,Set<? extends AnnotationElement> es,int depth)throws Exception{
    List<AnnotationElement> xs=new ArrayList<>(es);
    xs.sort(Comparator.comparing(AnnotationElement::getName));c.add(xs.size());
    Set<String> seen=new HashSet<>();
    for(AnnotationElement e:xs){require(seen.add(e.getName()),"duplicate annotation element");c.add(e.getName());encoded(c,e.getValue(),depth+1);}
  }
  static void annotations(Canon c,Set<? extends Annotation> as)throws Exception{
    List<Annotation> xs=new ArrayList<>(as);
    xs.sort(Comparator.comparing(Annotation::getType));c.add(xs.size());
    Set<String> seen=new HashSet<>();
    for(Annotation a:xs){require(seen.add(a.getType()),"duplicate annotation type");c.add(a.getType());c.add(a.getVisibility());elements(c,a.getElements(),0);}
  }
  static void field(Canon c,Field f)throws Exception{
    c.add(fieldKey(f));c.add(f.getAccessFlags());c.add(new TreeSet<>(f.getHiddenApiRestrictions()));
    annotations(c,f.getAnnotations());encoded(c,f.getInitialValue(),0);
  }
  static void signature(Canon c,Method m)throws Exception{
    c.add(methodKey(m));c.add(m.getAccessFlags());c.add(new TreeSet<>(m.getHiddenApiRestrictions()));
    annotations(c,m.getAnnotations());c.add(m.getParameters().size());
    for(MethodParameter p:m.getParameters()){c.add(p.getType());annotations(c,p.getAnnotations());}
  }
  static List<Method> methods(Iterable<? extends Method> it) {
    List<Method> xs=new ArrayList<>();it.forEach(xs::add);xs.sort(Comparator.comparing(ConservativeDexAudit::methodKey));Set<String> seen=new HashSet<>();for(Method m:xs)require(seen.add(methodKey(m)),"duplicate method descriptor");return xs;
  }
  static List<Field> fields(Iterable<? extends Field> it) {
    List<Field> xs=new ArrayList<>();it.forEach(xs::add);xs.sort(Comparator.comparing(ConservativeDexAudit::fieldKey));Set<String> seen=new HashSet<>();for(Field f:xs)require(seen.add(fieldKey(f)),"duplicate field descriptor");return xs;
  }
  static String shape(ClassDef d)throws Exception{
    Canon c=new Canon();c.add(d.getType());c.add(d.getAccessFlags());c.add(d.getSuperclass());
    c.add(d.getInterfaces().size());for(String i:d.getInterfaces())c.add(i);annotations(c,d.getAnnotations());
    for(Iterable<? extends Field> it:List.of(d.getStaticFields(),d.getInstanceFields())){List<Field> xs=fields(it);c.add(xs.size());for(Field f:xs)field(c,f);}
    for(Iterable<? extends Method> it:List.of(d.getDirectMethods(),d.getVirtualMethods())){List<Method> xs=methods(it);c.add(xs.size());for(Method m:xs)signature(c,m);}
    return c.hash();
  }
  static final Set<String> FORMATS=Set.of("Format10x","Format10t","Format11n","Format11x","Format12x","Format20t","Format21c","Format21ih","Format21lh","Format21s","Format21t","Format22b","Format22c","Format22s","Format22t","Format22x","Format23x","Format30t","Format31c","Format31i","Format31t","Format32x","Format35c","Format3rc","Format51l","ArrayPayload","PackedSwitchPayload","SparseSwitchPayload");
  static void instruction(Canon c,Instruction i){
    String format=i.getOpcode().format.name();
    if(!FORMATS.contains(format)||i instanceof UnknownInstruction||i instanceof DualReferenceInstruction||i instanceof VerificationErrorInstruction||i instanceof FieldOffsetInstruction||i instanceof InlineIndexInstruction||i instanceof VtableIndexInstruction)throw new Unsupported("unsupported-instruction");
    c.add(i.getOpcode().name());c.add(format);c.add(i.getCodeUnits());
    if(i instanceof OneRegisterInstruction a)c.add(a.getRegisterA());
    if(i instanceof TwoRegisterInstruction a)c.add(a.getRegisterB());
    if(i instanceof ThreeRegisterInstruction a)c.add(a.getRegisterC());
    if(i instanceof VariableRegisterInstruction a)c.add(a.getRegisterCount());
    if(i instanceof FiveRegisterInstruction a){int count=a.getRegisterCount();require(count>=0&&count<=5,"bad register count");int[] regs={a.getRegisterC(),a.getRegisterD(),a.getRegisterE(),a.getRegisterF(),a.getRegisterG()};for(int j=0;j<count;j++)c.add(regs[j]);}
    if(i instanceof RegisterRangeInstruction a)c.add(a.getStartRegister());
    if(i instanceof WideLiteralInstruction a)c.add(a.getWideLiteral());
    if(i instanceof OffsetInstruction a)c.add(a.getCodeOffset());
    if(i instanceof ReferenceInstruction a){c.add(a.getReferenceType());ref(c,a.getReference());}
    if(i instanceof SwitchPayload a){c.add(a.getSwitchElements().size());for(SwitchElement e:a.getSwitchElements()){c.add(e.getKey());c.add(e.getOffset());}}
    if(i instanceof ArrayPayload a){c.add(a.getElementWidth());c.add(a.getArrayElements().size());for(Number x:a.getArrayElements())c.add(x.longValue());}
  }
  static String body(Method m)throws Exception{
    Canon c=new Canon(); signature(c,m); MethodImplementation impl=m.getImplementation();
    if(impl==null)throw new Unsupported("no-executable-code");
    c.add(impl.getRegisterCount());int units=0;
    for(Instruction i:impl.getInstructions()){instruction(c,i);units=Math.addExact(units,i.getCodeUnits());}
    c.add("end-instructions");c.add(units);
    List<? extends TryBlock<? extends ExceptionHandler>> ts=impl.getTryBlocks();
    c.add(ts.size());
    for(TryBlock<? extends ExceptionHandler> t:ts){
      c.add(t.getStartCodeAddress());c.add(t.getCodeUnitCount());c.add(t.getExceptionHandlers().size());
      for(ExceptionHandler h:t.getExceptionHandlers()){c.add(h.getExceptionType());c.add(h.getHandlerCodeAddress());}
    }
    return c.hash();
  }
  static String allBodies(ClassDef d)throws Exception{
    Canon c=new Canon();c.add(shape(d));List<Method> xs=methods(d.getMethods());c.add(xs.size());
    for(Method m:xs){c.add(methodKey(m));if(m.getImplementation()==null){
      // Abstract declarations have no code; native implementation is unresolved.
      if((m.getAccessFlags()&0x400)==0)throw new Unsupported("nonabstract-without-code");
      c.add("abstract");
    }else c.add(body(m));}
    return c.hash();
  }
  static void validateDex(byte[] raw)throws Exception{
    require(raw.length>=112 && Arrays.equals(Arrays.copyOf(raw,8),new byte[]{'d','e','x','\n','0','3','9',0}),"unsupported exact DEX version");
    java.nio.ByteBuffer bb=java.nio.ByteBuffer.wrap(raw).order(java.nio.ByteOrder.LITTLE_ENDIAN);
    require(bb.getInt(32)==raw.length&&bb.getInt(36)==112&&bb.getInt(40)==0x12345678,"wrong DEX header");
    MessageDigest d=MessageDigest.getInstance("SHA-1");d.update(raw,32,raw.length-32);
    require(Arrays.equals(Arrays.copyOfRange(raw,12,32),d.digest()),"bad DEX SHA1");
    Adler32 a=new Adler32();a.update(raw,12,raw.length-12);
    require(a.getValue()==Integer.toUnsignedLong(bb.getInt(8)),"bad DEX Adler32");
  }
  static Map<String,ClassDef> load(Path path)throws Exception{
    Map<String,ClassDef> out=new HashMap<>();
    try(ZipFile z=new ZipFile(path.toFile())){
      Set<String> entries=new HashSet<>(),dexEntries=new HashSet<>();List<? extends ZipEntry> xs=Collections.list(z.entries());
      for(ZipEntry e:xs){require(entries.add(e.getName()),"duplicate ZIP member");if(!e.getName().matches("classes(?:[2-9]|[1-9][0-9]+)?\\.dex"))continue;
        dexEntries.add(e.getName());require(e.getSize()>112&&e.getSize()<512L*1024*1024,"DEX size bound");
        byte[] raw;try(InputStream in=z.getInputStream(e)){raw=in.readAllBytes();}
        validateDex(raw);
        DexBackedDexFile d=new DexBackedDexFile(null,raw);
        for(ClassDef c:d.getClasses())require(out.put(c.getType(),c)==null,"duplicate DEX class");
      }
      require(!dexEntries.isEmpty(),"missing DEX files");
      for(int i=1;i<=dexEntries.size();i++)require(dexEntries.contains("classes"+(i==1?"":Integer.toString(i))+".dex"),"noncontiguous DEX names");
    }
    require(!out.isEmpty(),"no DEX classes");return out;
  }
  static Method find(ClassDef c,String key){
    Method out=null;
    for(Method m:c.getMethods())if(methodKey(m).equals(key)){require(out==null,"duplicate DEX method");out=m;}
    return out;
  }
  static String status(String key,Map<String,ClassDef> src,Map<String,ClassDef> dst,Map<String,String> a,Map<String,String> b)throws Exception{
    String owner=key.split("->",2)[0];ClassDef x=src.get(owner),y=dst.get(owner);
    if(x==null)return "source-class-missing";if(y==null)return "target-class-missing";
    try{
      if(!a.containsKey(owner))a.put(owner,shape(x));
      if(!b.containsKey(owner))b.put(owner,shape(y));
      if(!a.get(owner).equals(b.get(owner)))return "owner-shape-changed";
      if(!key.contains("->"))return allBodies(x).equals(allBodies(y))?"matched":"class-full-changed";
      Method m=find(x,key),n=find(y,key);if(m==null)return "source-method-missing";if(n==null)return "target-method-missing";
      return body(m).equals(body(n))?"matched":"method-changed";
    }catch(Unsupported e){return "unsupported:"+e.getMessage();}
  }
  static Method fixture(String name,int access,int registerCount,int literal,int register,List<? extends TryBlock<? extends ExceptionHandler>> ts){
    return new ImmutableMethod("Lfixture;",name,List.of(),"I",access,Set.of(),Set.of(),
      new ImmutableMethodImplementation(registerCount,List.of(new ImmutableInstruction21s(Opcode.CONST_16,register,literal),new ImmutableInstruction11x(Opcode.RETURN,register)),ts,List.of()));
  }
  static Method stringFixture(String val){
    return new ImmutableMethod("Lfixture;","s",List.of(),"Ljava/lang/String;",9,Set.of(),Set.of(),
      new ImmutableMethodImplementation(1,List.of(new ImmutableInstruction21c(Opcode.CONST_STRING,0,new ImmutableStringReference(val)),new ImmutableInstruction11x(Opcode.RETURN_OBJECT,0)),List.of(),List.of()));
  }
  static ClassDef classFixture(Method first,Method second,int staticValue,String superclass,int flags){
    Field f=new ImmutableField("Lfixture;","state","I",9,new ImmutableIntEncodedValue(staticValue),Set.of(),Set.of());
    return new ImmutableClassDef("Lfixture;",flags,superclass,List.of(),null,Set.of(),List.of(f),List.of(first,second));
  }
  static String insn(Instruction i)throws Exception{Canon c=new Canon();instruction(c,i);return c.hash();}
  static void selfTest()throws Exception{
    Method x=fixture("m",9,2,2,0,List.of()),y=fixture("m",9,2,2,0,List.of());
    require(body(x).equals(body(y)),"same body mismatch");
    require(!body(x).equals(body(fixture("m",9,2,3,0,List.of()))),"literal change admitted");
    require(!body(x).equals(body(fixture("m",9,2,2,1,List.of()))),"register change admitted");
    require(!body(x).equals(body(fixture("m",9,3,2,0,List.of()))),"register count change admitted");
    require(!body(x).equals(body(fixture("m",10,2,2,0,List.of()))),"method flags change admitted");
    require(!body(stringFixture("hello")).equals(body(stringFixture("world"))),"symbolic string change admitted");
    require(!body(stringFixture("\ud800")).equals(body(stringFixture("\ud801"))),"unpaired UTF16 collision");
    List<ImmutableTryBlock> ta=List.of(new ImmutableTryBlock(0,2,List.of(new ImmutableExceptionHandler("Ljava/lang/Exception;",2))));
    List<ImmutableTryBlock> tb=List.of(new ImmutableTryBlock(0,2,List.of(new ImmutableExceptionHandler("Ljava/lang/Throwable;",2))));
    List<ImmutableTryBlock> tc=List.of(new ImmutableTryBlock(0,2,List.of(new ImmutableExceptionHandler("Ljava/lang/Exception;",3))));
    require(!body(fixture("m",9,2,2,0,ta)).equals(body(fixture("m",9,2,2,0,tb))),"try type change admitted");
    require(!body(fixture("m",9,2,2,0,ta)).equals(body(fixture("m",9,2,2,0,tc))),"handler address change admitted");
    Method s1=fixture("s",9,2,2,0,List.of()),s2=fixture("s",9,2,3,0,List.of());
    ClassDef c1=classFixture(x,s1,1,"Ljava/lang/Object;",1),c2=classFixture(y,s2,1,"Ljava/lang/Object;",1);
    require(shape(c1).equals(shape(c2)),"body-only sibling change altered owner declaration shape");
    require(!allBodies(c1).equals(allBodies(c2)),"sibling body changed but class rule admitted");
    require(!shape(c1).equals(shape(classFixture(x,s1,2,"Ljava/lang/Object;",1))),"field initial value change admitted");
    require(!shape(c1).equals(shape(classFixture(x,s1,1,"Lother;",1))),"superclass change admitted");
    require(!shape(c1).equals(shape(classFixture(x,s1,1,"Ljava/lang/Object;",17))),"class flags change admitted");
    boolean bad=false;try{ref(new Canon(),new ImmutableMethodHandleReference(4,new ImmutableMethodReference("Lfixture;","m",List.of(),"I")));}catch(Unsupported e){bad=true;}
    require(bad,"unhandled reference type admitted");
    bad=false;try{instruction(new Canon(),new ImmutableInstruction21c(Opcode.CONST_METHOD_HANDLE,0,new ImmutableMethodHandleReference(4,new ImmutableMethodReference("Lfixture;","m",List.of(),"I"))));}catch(Unsupported e){bad=true;}
    require(bad,"unsupported linked instruction reference admitted");
    require(!insn(new ImmutableInstruction35c(Opcode.INVOKE_STATIC,0,0,0,0,0,0,new ImmutableMethodReference("Lfixture;","one",List.of(),"I"))).equals(insn(new ImmutableInstruction35c(Opcode.INVOKE_STATIC,0,0,0,0,0,0,new ImmutableMethodReference("Lfixture;","two",List.of(),"I")))),"symbolic method operand change admitted");
    require(!insn(new ImmutableInstruction21c(Opcode.SGET,0,new ImmutableFieldReference("Lfixture;","alpha","I"))).equals(insn(new ImmutableInstruction21c(Opcode.SGET,0,new ImmutableFieldReference("Lfixture;","beta","I")))),"symbolic field operand change admitted");
    require(!insn(new ImmutableInstruction21t(Opcode.IF_EQZ,0,2)).equals(insn(new ImmutableInstruction21t(Opcode.IF_EQZ,0,3))),"branch offset changed but admitted");
    bad=false;try{validateDex(new byte[112]);}catch(IllegalArgumentException e){bad=true;}require(bad,"invalid DEX admitted");
    System.out.println("20 fault/positive semantic assertions PASS");
  }
  public static void main(String[] args)throws Exception{
    if(args.length==1&&args[0].equals("--self-test")){selfTest();return;}
    require(args.length==4,"source APK candidate DEX ZIP observed profile output dir");
    Path source=Path.of(args[0]),target=Path.of(args[1]),profile=Path.of(args[2]),out=Path.of(args[3]);
    require(!Files.exists(out),"output must be fresh");Files.createDirectory(out);
    Map<String,ClassDef> src=load(source),dst=load(target);
    Map<String,String> a=new HashMap<>(),b=new HashMap<>();Set<String> seen=new HashSet<>();Map<String,Integer> counts=new TreeMap<>();
    try(BufferedWriter rules=Files.newBufferedWriter(out.resolve("derived-profile.txt"),StandardCharsets.UTF_8);
        BufferedWriter results=Files.newBufferedWriter(out.resolve("audit.tsv"),StandardCharsets.UTF_8)){
      for(String line:Files.readAllLines(profile,StandardCharsets.UTF_8)){
        if(line.isBlank()||line.startsWith("#"))continue;
        int p=line.indexOf('L');require(p>=0,"unknown profile grammar");String flags=line.substring(0,p),key=line.substring(p);
        require(flags.matches("[HSP]*")&&flags.chars().distinct().count()==flags.length()&&seen.add(key),"profile flags or duplicate descriptor");
        require(!key.contains("\t")&&!key.contains("\r"),"invalid profile descriptor");
        String result;
        if(key.contains("+")||key.contains("[" )&&!key.contains("->"))result="unsupported-profile-rule";
        else if(key.contains("->")!=!flags.isEmpty())result="unsupported-profile-kind";
        else result=status(key,src,dst,a,b);
        counts.merge(result,1,Integer::sum);results.write(flags+"\t"+key+"\t"+result+"\n");
        if(result.equals("matched"))rules.write(line+"\n");
      }
    }
    require(counts.getOrDefault("matched",0)>0,"empty derived candidate profile");
    System.out.println("Direct conservative static audit: "+counts);
  }
}

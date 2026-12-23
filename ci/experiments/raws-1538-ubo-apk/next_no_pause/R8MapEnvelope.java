// Standalone diagnostic transport; no mapping/source lines are logged.
// Public-key sealed exact build mapping. Do not put private key in repository.
import java.io.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.security.interfaces.RSAKey;
import java.security.spec.*;
import java.util.Arrays;
import java.util.zip.*;
import javax.crypto.*;
import javax.crypto.spec.*;

class R8MapEnvelope {
    static final byte[] MAGIC="R8MAP01\n".getBytes(StandardCharsets.US_ASCII);
    static final int MAX=256*1024*1024;
    static final OAEPParameterSpec OAEP=new OAEPParameterSpec(
        "SHA-256","MGF1",MGF1ParameterSpec.SHA256,PSource.PSpecified.DEFAULT);
    static byte[] read(Path p) throws IOException {
        if(!Files.isRegularFile(p,LinkOption.NOFOLLOW_LINKS)||Files.size(p)>MAX)
            throw new IOException("Refusing invalid input file");
        return Files.readAllBytes(p);
    }
    static void create(Path p,byte[] b) throws IOException{
        Files.write(p,b,StandardOpenOption.CREATE_NEW);
    }
    static void require(boolean ok,String msg)throws IOException{if(!ok)throw new IOException(msg);}
    static void checkKey(Key k)throws IOException{
        require(k instanceof RSAKey && ((RSAKey)k).getModulus().bitLength()>=3072,
            "RSA key must be >=3072 bits");
    }
    static byte[] zip(byte[] m)throws IOException{
        ByteArrayOutputStream bos=new ByteArrayOutputStream();
        try(GZIPOutputStream gos=new GZIPOutputStream(bos)){gos.write(m);}
        return bos.toByteArray();
    }
    static byte[] unzip(byte[] z)throws IOException{
        ByteArrayOutputStream bos=new ByteArrayOutputStream();
        try(GZIPInputStream gis=new GZIPInputStream(new ByteArrayInputStream(z))){
            byte[] buf=new byte[65536];int n,total=0;
            while((n=gis.read(buf))!=-1){total+=n;require(total<=MAX,"mapping too large");bos.write(buf,0,n);}
        }
        return bos.toByteArray();
    }
    static byte[] sha(byte[] b)throws Exception{return MessageDigest.getInstance("SHA-256").digest(b);}
    static void validateAad(byte[] aad)throws IOException{
        require(aad.length>0&&aad.length<2048,"invalid context binding");
    }
    static byte[] seal(PublicKey key,byte[] data,byte[] aad)throws Exception{
        checkKey(key);validateAad(aad);
        SecureRandom rng=new SecureRandom();
        byte[] raw=new byte[32],iv=new byte[12];rng.nextBytes(raw);rng.nextBytes(iv);
        Cipher rsa=Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
        rsa.init(Cipher.ENCRYPT_MODE,key,OAEP,rng);byte[] wrapped=rsa.doFinal(raw);
        Cipher aes=Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.ENCRYPT_MODE,new SecretKeySpec(raw,"AES"),new GCMParameterSpec(128,iv),rng);
        aes.updateAAD(MAGIC);aes.updateAAD(aad);
        byte[] body=aes.doFinal(zip(data));
        ByteBuffer out=ByteBuffer.allocate(MAGIC.length+2+wrapped.length+iv.length+body.length);
        out.put(MAGIC).putShort((short)wrapped.length).put(wrapped).put(iv).put(body);
        Arrays.fill(raw,(byte)0);return out.array();
    }
    static byte[] open(PrivateKey key,byte[] env,byte[] aad)throws Exception{
        checkKey(key);validateAad(aad);
        ByteBuffer in=ByteBuffer.wrap(env);
        require(in.remaining()>MAGIC.length+2+12+16,"bad envelope");
        byte[] magic=new byte[MAGIC.length];in.get(magic);require(Arrays.equals(magic,MAGIC),"wrong envelope");
        int k=Short.toUnsignedInt(in.getShort());
        require(k>=384&&k<=1024&&in.remaining()>k+12+16,"bad wrapped key");
        byte[] wrapped=new byte[k],iv=new byte[12];in.get(wrapped);in.get(iv);
        byte[] body=new byte[in.remaining()];in.get(body);
        Cipher rsa=Cipher.getInstance("RSA/ECB/OAEPWithSHA-256AndMGF1Padding");
        rsa.init(Cipher.DECRYPT_MODE,key,OAEP);byte[] raw=rsa.doFinal(wrapped);
        require(raw.length==32,"bad AES key");
        Cipher aes=Cipher.getInstance("AES/GCM/NoPadding");
        aes.init(Cipher.DECRYPT_MODE,new SecretKeySpec(raw,"AES"),new GCMParameterSpec(128,iv));
        aes.updateAAD(MAGIC);aes.updateAAD(aad);
        byte[] result=unzip(aes.doFinal(body));Arrays.fill(raw,(byte)0);return result;
    }
    public static void main(String[] x)throws Exception{
        if(x.length==3&&x[0].equals("keygen")){
            KeyPairGenerator g=KeyPairGenerator.getInstance("RSA");g.initialize(3072);
            KeyPair kp=g.generateKeyPair();
            create(Path.of(x[1]),kp.getPublic().getEncoded());create(Path.of(x[2]),kp.getPrivate().getEncoded());
            System.out.println("R8 mapping proof recipient public-key SHA256="+java.util.HexFormat.of().formatHex(sha(kp.getPublic().getEncoded())));
        }else if(x.length==5&&x[0].equals("seal")){
            PublicKey key=KeyFactory.getInstance("RSA").generatePublic(new X509EncodedKeySpec(read(Path.of(x[1]))));
            create(Path.of(x[3]),seal(key,read(Path.of(x[2])),x[4].getBytes(StandardCharsets.UTF_8)));
            System.out.println("R8 mapping ciphertext created; no plaintext emitted");
        }else if(x.length==5&&x[0].equals("open")){
            PrivateKey key=KeyFactory.getInstance("RSA").generatePrivate(new PKCS8EncodedKeySpec(read(Path.of(x[1]))));
            create(Path.of(x[3]),open(key,read(Path.of(x[2])),x[4].getBytes(StandardCharsets.UTF_8)));
            System.out.println("R8 mapping ciphertext authenticated and opened locally");
        }else throw new IllegalArgumentException("Use keygen, seal, or open with required exact files");
    }
}

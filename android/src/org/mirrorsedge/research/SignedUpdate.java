package org.mirrorsedge.research;

import java.math.BigInteger;
import java.security.KeyFactory;
import java.security.Signature;
import java.security.spec.RSAPublicKeySpec;
import java.util.Base64;

final class SignedUpdate {
    static byte[] verify(String publicModulus, String data, String signature) throws Exception {
        Base64.Decoder b64=Base64.getDecoder();
        byte[] raw=b64.decode(data);
        Signature verifier=Signature.getInstance("SHA256withRSA");
        verifier.initVerify(KeyFactory.getInstance("RSA").generatePublic(
            new RSAPublicKeySpec(new BigInteger(1,b64.decode(publicModulus)),BigInteger.valueOf(65537))));
        verifier.update(raw);
        if (!verifier.verify(b64.decode(signature))) throw new SecurityException();
        return raw;
    }
}

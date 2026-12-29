"""The presentation layer consumes the same restricted portal views on either server."""
import hashlib
import hmac
import realm_config as cfg

class CMaNGOS:
    def register(self, query, name, password, salt, proof):
        return query('CALL portal_register_public(%s,%s,%s)', (name.upper(),salt,proof))

    def change(self, query, account, name, ip, password, salt, proof, agent):
        return query('CALL security_change(%s,%s,%s,%s,%s,%s,%s)',
                     (account['id'],name,ip,account['version_tag'],salt,proof,agent))

    def match(self, user, password, account, srp):
        return srp(user,password,account)

class MaNGOSOne(CMaNGOS):
    @staticmethod
    def identity(user, password):
        return hashlib.sha1(f'{user}:{password}'.upper().encode('ascii')).hexdigest().upper()

    def register(self, query, name, password, salt, proof):
        return query('CALL portal_register_public(%s,%s,%s,%s)',
                     (name.upper(),salt,proof,self.identity(name,password)))

    def change(self, query, account, name, ip, password, salt, proof, agent):
        return query('CALL security_change(%s,%s,%s,%s,%s,%s,%s,%s)',
                     (account['id'],name,ip,account['version_tag'],salt,proof,
                      self.identity(name,password),agent))

    def match(self, user, password, account, srp):
        # Native console accounts acquire SRP fields at their first realmd login.
        if account and account.get('initial_proof'):
            material=account['nonce']+self.identity(user,password)
            expected=hashlib.sha256(material.encode('ascii')).hexdigest()
            return hmac.compare_digest(expected,account['initial_proof'])
        return srp(user,password,account)

BACKENDS={'cmangos':CMaNGOS,'one':MaNGOSOne}
adapter=BACKENDS[cfg.IMPLEMENTATION]()

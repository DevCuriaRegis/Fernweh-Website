def classify(row,auth,world):
    if not auth or not world or row['realmflags']&3:return 'Offline'
    if row['allowedSecurityLevel']:return 'Restricted'
    return 'Online'

def uptime_seconds(row,world):
    age,beat=row.get('seconds_up'),row.get('heartbeat')
    if not world or row['realmflags']&3 or age is None or beat is None or not 0<=beat<=age or age-beat>720:return -1
    return int(age)

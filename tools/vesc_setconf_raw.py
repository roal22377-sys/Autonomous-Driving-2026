# Write a raw motor config (COMM_SET_MCCONF) read earlier with tools/vesc_getconf_raw.py. Usage on the car: python3 vesc_setconf_raw.py <mcconf.bin> (port /dev/sensors/vesc; nothing else may hold it). Read back afterwards and compare.
import os, sys, time, termios, select
exec(open('/tmp/vesc_getconf_raw.py').read().split('fd=os.open')[0])   # crc16, pkt
blob=open(sys.argv[1],'rb').read()
assert len(blob)==434 and blob[0]==14, 'unexpected config file'
fd=os.open('/dev/sensors/vesc',os.O_RDWR|os.O_NOCTTY)
a=termios.tcgetattr(fd);a[0]=0;a[1]=0;a[3]=0;a[2]|=termios.CLOCAL|termios.CREAD;termios.tcsetattr(fd,termios.TCSANOW,a);termios.tcflush(fd,termios.TCIOFLUSH)
os.write(fd,pkt(bytes([13])+blob[1:]))           # COMM_SET_MCCONF
buf=b''; t=time.time()
while time.time()-t<4:
    r,_,_=select.select([fd],[],[],0.2)
    if r: buf+=os.read(fd,4096)
print('reply bytes', buf[:8].hex())

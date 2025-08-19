import socket
import sys
import os
import pickle
import random
import time

def sendMovie( fileName, cHost, cUDPport, sessionID):
	dest = (cHost, cUDPport)
	su = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
	# to guarantee that the send buffer has space for the biggest JPEG files
	su.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 32000) 
	frameNo = 1
	seqNo = 0
	timestamp = 0
	ts_incr = 90000 / 20
	fr = open(fileName, 'rb')

	try:	
		while True:
			dat = fr.read(5)
			if len(dat) == 0: 
					return
			if len(dat) < 5:
				print("Error: incomplete frame lenght data")
				return


			#print(f"dat: {dat}")
			imageLen = int(dat)#int.from_bytes(dat, byteorder='big')
			#print(f"ImageLen: {imageLen}")


			dat=fr.read(imageLen)

			if len(dat) < imageLen:
				print("Error: incomplete frame data")
				return
			if frameNo % 100 == 0:
				print(f'nseq={frameNo} JPEG file size = {len(dat)}')

			rtp_header = bytearray(12)
			#Version (2), Padding (1), Extension (1), CC (4)
			rtp_header[0]= (2<<6) | (0<<5) | (0<<4) | 0
			#Marker (1), Payload Type (7)
			rtp_header[1]= (0<<7) | 26
			#Sequence Number (16)
			rtp_header[2] = (frameNo >> 8) & 0xFF #High-order bits
			rtp_header[3] = frameNo & 0xFF #Low-order bist
			#Timestamp (32)
			rtp_header[4] = (timestamp >> 24) & 0xFF
			rtp_header[5] = (timestamp >> 16) & 0xFF
			rtp_header[6] = (timestamp >> 8) & 0xFF
			rtp_header[7] = timestamp & 0xFF
			#SSRC (32)
			rtp_header[8] = (sessionID >> 24) & 0xFF
			rtp_header[9] = (sessionID >> 16) & 0xFF
			rtp_header[10] = (sessionID >> 8) & 0xFF
			rtp_header[11] = sessionID & 0xFF

			dat = rtp_header + dat

			su.sendto(dat, dest)

			seqNo += 1
			timestamp = int(timestamp + ts_incr)
			
			time.sleep(0.05)  # one image every 50 ms
			frameNo = frameNo+1
	finally:
		fr.close()
		su.close()


def handleClient( clientHost, sock):
	# receive fileName and UDP port
	# reply with random sessionID, -1 if file not available

	nreq = sock.recv(128)
	req = pickle.loads(nreq)
	fileName = req[1]
	clientUDPPort = req[0]
	if not os.path.exists(fileName):
		rep=(-1,)
		sock.send(pickle.dumps(rep))
		return
	
	sid = random.randint(0,4000000)
	rep=(sid,)
	sock.send(pickle.dumps(rep))
	#wait for ack from client
	rep = sock.recv(128)
	if rep.decode() == "Go":
		sock.close()
		sendMovie( fileName, clientHost, clientUDPPort, sid)

if __name__ == "__main__":
    # python Server.py serverTCPPort
	if len(sys.argv)!=2:
		print("Usage: python3 Client.py  ServerTCPControlPort")
		sys.exit(1)
	else:
		serverTCPControlPort = int(sys.argv[1])
		st = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
		try:
			st.bind(("0.0.0.0", serverTCPControlPort))
		except socket.error as e:
			print(f"Error binding TCP server socket: {e}")
			st.close()
			sys.exit(2)
		st.listen(1)
		while True:
			print("Waiting for client")
			try:
				sa, end = st.accept()
			except KeyboardInterrupt:
				print("server exiting")
				st.close()
				sys.exit(0)
			print(f"Handling client connecting from {end}")
			handleClient( end[0], sa )



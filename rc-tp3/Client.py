from tkinter import *
import tkinter.messagebox
from PIL import Image, ImageTk
import socket
import threading, sys, traceback, os
import sys
import time
import pickle
import select

class Client:
    def __init__(self, master, sId, pUDP, sTCP):
        self.master = master
        self.createWidgets()
        self.frameNo=1
        self.socketUDP = self.createUDPSocket(pUDP)
        self.socketTCP = sTCP
        self.sessionId = sId
        self.imageFile = 'temp.jpeg'
        self.start_time = None
        self.last_time = None


    def createUDPSocket(self, portUDP):
        try:
            s = socket.socket( socket.AF_INET, socket.SOCK_DGRAM)
            s.bind( ("0.0.0.0", portUDP))
            s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 32000)
            
        except socket.error as e:
            print(f"Error binding socket: {e}")
            sys.exit(2)
        return s
        
    def createWidgets(self):
        """Build GUI."""
        # Create Play button		
        self.start = Button(self.master, width=20, padx=3, pady=3)
        self.start["text"] = "Play"
        self.start["command"] = self.playMovie
        self.start.grid(row=1, column=1, padx=2, pady=2)
        
        # Create End button		
        self.start = Button(self.master, width=20, padx=3, pady=3)
        self.start["text"] = "End"
        self.start["command"] = self.closeWindow
        self.start.grid(row=1, column=2, padx=2, pady=2)
        # Create a label to display the movie
        self.label = Label(self.master, height=19)
        self.label.grid(row=0, column=0, columnspan=4, sticky=W+E+N+S, padx=5, pady=5)
        
    def playMovie(self):
        self.start_time = time.time()
        threading.Thread(target=self.playJPEGs).start()
        self.socketTCP.send("Go".encode())
        self.socketTCP.close() 
        
    def playJPEGs(self):
        last_seq_number = -1

        while True:
            infds, outfds, errfds = select.select([self.socketUDP],[],[], 2)
            if infds==[]:
                break
            dat, r = self.socketUDP.recvfrom( 16384 )
            if len(dat) < 12:
                print("Error: Incorrect RTP packet size")
                continue
            

            #Extrair 1o byte
            rtp_version = (dat[0] & 0xC0) >> 6 # ler 2 primeiros bits
            rtp_padding = (dat[0] & 0x20) >> 5 # ler 3o bit
            rtp_extension = (dat[0] & 0x10) >> 4 # ler 4o bit
            rtp_cc = (dat[0] & 0x0F) # ler 4 ultimos bits
            #Extrair 2o byte
            rtp_marker = (dat[1] & 0x80) >> 7 # ler 1o bit
            rtp_payload = (dat[1] & 0x7F) # ler 7 ultimos bits
            #Extrair 3o e 4o bytes - sequence number
            rtp_sequence = (dat[2] << 8) | dat[3]
            #Extrair 5o a 8o bytes - timestamp
            rtp_timestamp = (dat[4] << 24) | (dat[5] << 16) | (dat[6] << 8) | dat[7]
            #Extrair 9o a 12o bytes - ssrc identifier
            rtp_ssrc = (dat[8] << 24) | (dat[9] << 16) | (dat[10] << 8) | dat[11]

            #Check
            if rtp_version != 2:
                print("Error: Incorrect RTP version")
                continue
            if rtp_padding != 0:
                print("Error: Incorrect RTP padding")
                continue
            if rtp_extension != 0:
                print("Error: Incorrect RTP extension")
                continue
            if rtp_cc != 0:
                print("Error: Incorrect RTP number of contributing sources")
                continue
            if rtp_marker != 0:
                print("Error: Incorrect RTP marker")
                continue
            if rtp_payload != 26:
                print("Error: Incorrect RTP payload type")
                continue
            if rtp_ssrc != self.sessionId:
                print("Error: Incorrect RTP SSRC identifier")
                continue
            if rtp_sequence <= last_seq_number:
                print("Error: Incorrect RTP sequence number")
                continue

            last_seq_number = rtp_sequence
            current_time = time.time()
            self.last_time = current_time

            dat = dat[12:]

            # print(f'len={len(dat)}')
            fw = open('temp.jpeg', 'wb')
            fw.write(dat)
            fw.close()
            img = Image.open(self.imageFile)
            w = img.width
            l = img.height
            # print(f'w={w}. l={l}')
            photo = ImageTk.PhotoImage(img)
            self.label.configure(image = photo,height=l)
            self.label.image = photo
            self.frameNo = self.frameNo+1
            
    def closeWindow(self):
        print("Destroying window")
        self.master.destroy() # Close the gui window
        os.remove(self.imageFile)

            
def contactServer( serverName, serverTCPControlPort, ClientUDPport, fileName):
    s = socket.socket( socket.AF_INET, socket.SOCK_STREAM )
    # connect to server control port and send message with file name and clientUDPport
    # receive a sessionID; only used for checking
    try:
        s.connect((serverName, serverTCPControlPort))
    except socket.error as e:
        print(f"Error connect TCP server socket: {e}")
        s.close()
        sys.exit(3)
    msg = ( ClientUDPport, fileName )
    nmsg = pickle.dumps(msg)
    s.send(nmsg)
    nrep = s.recv(128)
    rep = pickle.loads(nrep)
    print(f'SessionId = {rep[0]}')
    return rep[0], s

if __name__ == "__main__":
    # python3 Client.py ServerName ServerTCPControlPort ClientUDPport fileName
    if len(sys.argv)!=5:
        print("Usage: python3 Client.py ServerName ServerTCPControlPort ClientUDPport fileName")
        sys.exit(1)
    else:
        serverName = sys.argv[1]
        serverTCPControlPort = int(sys.argv[2])
        clientUDPport = int(sys.argv[3])
        fileName = sys.argv[4]
        # contact server, obtaining a session ID. -1 if file does not exist
        sessionId, sockTCP = contactServer( serverName, serverTCPControlPort, clientUDPport, fileName)
        if sessionId < 0:
            print("Server refused to send video!")
            sys.exit(2)
        else:
            print("Creating window to play video")
            root = Tk()
            # Create a new client
            app = Client(root, sessionId, clientUDPport, sockTCP)
            app.master.title("Player")
            root.mainloop()

#ifndef PORTABLE_SOCKET_H
#define PORTABLE_SOCKET_H

#ifdef _WIN32
    #ifndef WIN32_LEAN_AND_MEAN
        #define WIN32_LEAN_AND_MEAN
    #endif
    #include <winsock2.h>
    #include <ws2tcpip.h>
    typedef SOCKET socket_t;
    #define CLOSE_SOCKET(s) closesocket(s)
    #define INVALID_SOCKET_VAL INVALID_SOCKET
    #define SOCKET_ERR_VAL SOCKET_ERROR
    #define GET_SOCKET_ERR() WSAGetLastError()
    
    // Inicialización de sockets en Windows
    static inline int init_sockets(void) {
        WSADATA wsa;
        return WSAStartup(MAKEWORD(2, 2), &wsa) == 0;
    }
    
    // Cierre de sockets en Windows
    static inline void cleanup_sockets(void) {
        WSACleanup();
    }
#else
    #include <sys/socket.h>
    #include <netinet/in.h>
    #include <arpa/inet.h>
    #include <unistd.h>
    #include <netdb.h>
    #include <sys/select.h>
    #include <errno.h>
    typedef int socket_t;
    #define CLOSE_SOCKET(s) close(s)
    #define INVALID_SOCKET_VAL -1
    #define SOCKET_ERR_VAL -1
    #define GET_SOCKET_ERR() errno
    
    static inline int init_sockets(void) {
        return 1; // No-op en Unix
    }
    
    static inline void cleanup_sockets(void) {
        // No-op en Unix
    }
#endif

#endif // PORTABLE_SOCKET_H

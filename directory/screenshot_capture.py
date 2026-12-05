import http.client
import ipaddress
import os
import select
import socket
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, urlunsplit

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.firefox.service import Service as FirefoxService

from .forms import _compress_uploaded_image


class ScreenshotCaptureError(Exception):
    pass


def _resolve_public_addresses(host, port):
    try:
        addresses = [ipaddress.ip_address(host)]
    except ValueError:
        try:
            results = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError, ValueError) as error:
            raise ScreenshotCaptureError('The website host could not be resolved.') from error
        addresses = list(
            dict.fromkeys(
                ipaddress.ip_address(result[4][0].split('%', 1)[0])
                for result in results
            )
        )

    if not addresses or any(not address.is_global for address in addresses):
        raise ScreenshotCaptureError('The website resolves to a non-public address.')
    return addresses


def _connect_public_address(host, port, timeout=10):
    last_error = None
    for address in _resolve_public_addresses(host, port):
        try:
            return socket.create_connection((str(address), port), timeout=timeout)
        except OSError as error:
            last_error = error
    raise ScreenshotCaptureError('A public website address could not be reached.') from last_error


def validate_capture_url(url):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError as error:
        raise ScreenshotCaptureError('The website address is invalid.') from error
    if port is None:
        port = 443 if parsed.scheme == 'https' else 80

    if (
        parsed.scheme not in {'http', 'https'}
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or port not in ({443} if parsed.scheme == 'https' else {80})
    ):
        raise ScreenshotCaptureError('Only public HTTP and HTTPS website addresses can be captured.')

    _resolve_public_addresses(parsed.hostname, port)
    return parsed


class _PublicOnlyProxyHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    timeout = 45
    max_request_bytes = 1024 * 1024
    max_response_bytes = 20 * 1024 * 1024

    def log_message(self, _format, *_args):
        return

    def do_CONNECT(self):
        try:
            target = urlsplit(f'//{self.path}')
            host = target.hostname
            port = target.port if target.port is not None else 443
            if not host or target.username is not None or target.password is not None or port != 443:
                self.send_error(403)
                return
            upstream = _connect_public_address(host, port)
        except (ScreenshotCaptureError, OSError, ValueError):
            self.send_error(502)
            return

        self.connection.settimeout(self.timeout)
        self.wfile.write(b'HTTP/1.1 200 Connection Established\r\n\r\n')
        self.wfile.flush()
        upstream.settimeout(self.timeout)
        try:
            self._relay_tunnel(upstream)
        finally:
            upstream.close()

    def _relay_tunnel(self, upstream):
        sockets = (self.connection, upstream)
        while True:
            readable, _, _ = select.select(sockets, [], [], self.timeout)
            if not readable:
                return
            for source in readable:
                data = source.recv(65536)
                if not data:
                    return
                destination = upstream if source is self.connection else self.connection
                destination.sendall(data)

    def do_GET(self):
        self._forward_http_request()

    def do_HEAD(self):
        self._forward_http_request()

    def do_POST(self):
        self._forward_http_request()

    def do_OPTIONS(self):
        self._forward_http_request()

    def _forward_http_request(self):
        try:
            parsed = urlsplit(self.path)
            if (
                parsed.scheme != 'http'
                or not parsed.hostname
                or parsed.username is not None
                or parsed.password is not None
            ):
                self.send_error(403)
                return
            port = parsed.port if parsed.port is not None else 80
            if port != 80:
                self.send_error(403)
                return
            length = int(self.headers.get('Content-Length', '0'))
            if length < 0 or length > self.max_request_bytes or self.headers.get('Transfer-Encoding'):
                self.send_error(413)
                return
            upstream = _connect_public_address(parsed.hostname, port)
            body = self.rfile.read(length) if length else None
            request_path = urlunsplit(('', '', parsed.path or '/', parsed.query, ''))
            headers = {
                key: value
                for key, value in self.headers.items()
                if key.lower() not in {
                    'connection',
                    'keep-alive',
                    'proxy-authorization',
                    'proxy-connection',
                    'te',
                    'trailer',
                    'transfer-encoding',
                    'upgrade',
                }
            }
            headers['Host'] = parsed.netloc
            headers['Connection'] = 'close'

            connection = http.client.HTTPConnection(parsed.hostname, port, timeout=10)
            connection.sock = upstream
            connection.request(self.command, request_path, body=body, headers=headers)
            response = connection.getresponse()
            response_body = response.read(self.max_response_bytes + 1)
            if len(response_body) > self.max_response_bytes:
                self.send_error(502)
                return

            connection_headers = {
                value.strip().lower()
                for value in response.getheader('Connection', '').split(',')
            }
            excluded_headers = {
                'connection',
                'keep-alive',
                'proxy-authenticate',
                'proxy-authorization',
                'te',
                'trailer',
                'transfer-encoding',
                'upgrade',
            } | connection_headers
            self.send_response(response.status, response.reason)
            for key, value in response.getheaders():
                if key.lower() not in excluded_headers and key.lower() != 'content-length':
                    self.send_header(key, value)
            self.send_header('Content-Length', str(len(response_body)))
            self.send_header('Connection', 'close')
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(response_body)
            self.close_connection = True
        except (OSError, ScreenshotCaptureError, ValueError, http.client.HTTPException):
            self.send_error(502)
        finally:
            if 'upstream' in locals():
                upstream.close()


class _PublicOnlyProxy(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _start_public_only_proxy():
    server = _PublicOnlyProxy(('127.0.0.1', 0), _PublicOnlyProxyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def _browser_environment(temporary_directory):
    return {
        'PATH': os.environ.get('PATH', ''),
        'HOME': temporary_directory,
        'TMPDIR': temporary_directory,
        'XDG_CACHE_HOME': temporary_directory,
        'XDG_CONFIG_HOME': temporary_directory,
        'LANG': 'C.UTF-8',
    }


def _capture_firefox_screenshot(
    url,
    browser_binary,
    webdriver_binary,
    proxy_port,
    temporary_directory,
):
    options = FirefoxOptions()
    options.binary_location = browser_binary
    options.add_argument('-headless')
    for preference, value in {
        'app.update.enabled': False,
        'browser.shell.checkDefaultBrowser': False,
        'datareporting.healthreport.uploadEnabled': False,
        'javascript.enabled': False,
        'media.peerconnection.enabled': False,
        'network.captive-portal-service.enabled': False,
        'network.connectivity-service.enabled': False,
        'network.dns.disablePrefetch': True,
        'network.http.speculative-parallel-limit': 0,
        'network.prefetch-next': False,
        'network.proxy.allow_hijacking_localhost': True,
        'network.proxy.failover_direct': False,
        'network.proxy.http': '127.0.0.1',
        'network.proxy.http_port': proxy_port,
        'network.proxy.no_proxies_on': '',
        'network.proxy.share_proxy_settings': True,
        'network.proxy.ssl': '127.0.0.1',
        'network.proxy.ssl_port': proxy_port,
        'network.proxy.type': 1,
        'network.trr.mode': 5,
        'toolkit.telemetry.enabled': False,
    }.items():
        options.set_preference(preference, value)

    service = FirefoxService(
        executable_path=webdriver_binary,
        env=_browser_environment(temporary_directory),
    )
    driver = None
    try:
        driver = webdriver.Firefox(service=service, options=options)
        driver.set_page_load_timeout(30)
        driver.set_window_size(1280, 800)
        driver.get(url)
        return driver.get_screenshot_as_png()
    except TimeoutException as error:
        raise ScreenshotCaptureError('The website screenshot timed out.') from error
    except WebDriverException as error:
        raise ScreenshotCaptureError('Firefox could not capture the website.') from error
    finally:
        if driver is not None:
            driver.quit()


def capture_website_screenshot(
    url,
    browser_binary,
    browser_engine='chromium',
    webdriver_binary=None,
):
    parsed = validate_capture_url(url)
    if browser_engine not in {'chromium', 'firefox'}:
        raise ScreenshotCaptureError('The screenshot browser is not supported.')
    if browser_engine == 'firefox' and not webdriver_binary:
        raise ScreenshotCaptureError('Firefox capture requires geckodriver.')

    with tempfile.TemporaryDirectory(prefix='webjin-screenshot-') as temporary_directory:
        screenshot_path = os.path.join(temporary_directory, 'screenshot.png')
        profile_path = os.path.join(temporary_directory, 'profile')
        proxy, proxy_thread = _start_public_only_proxy()
        screenshot_bytes = None
        try:
            if browser_engine == 'chromium':
                command = [
                    browser_binary,
                    '--headless=new',
                    '--disable-gpu',
                    '--disable-background-networking',
                    '--disable-component-update',
                    '--disable-default-apps',
                    '--disable-dns-prefetch',
                    '--disable-extensions',
                    '--disable-javascript',
                    '--disable-quic',
                    '--disable-sync',
                    '--no-first-run',
                    '--host-resolver-rules=MAP * ~NOTFOUND',
                    f'--proxy-server=http://127.0.0.1:{proxy.server_port}',
                    '--proxy-bypass-list=<-loopback>',
                    f'--user-data-dir={profile_path}',
                    '--window-size=1280,800',
                    '--timeout=30000',
                    '--virtual-time-budget=3000',
                    f'--screenshot={screenshot_path}',
                    urlunsplit(parsed),
                ]
                try:
                    result = subprocess.run(
                        command,
                        check=False,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=45,
                        env=_browser_environment(temporary_directory),
                    )
                except subprocess.TimeoutExpired as error:
                    raise ScreenshotCaptureError(
                        'The website screenshot timed out.'
                    ) from error
                if result.returncode:
                    raise ScreenshotCaptureError(
                        'Chromium could not capture the website.'
                    )
            else:
                screenshot_bytes = _capture_firefox_screenshot(
                    urlunsplit(parsed),
                    browser_binary,
                    webdriver_binary,
                    proxy.server_port,
                    temporary_directory,
                )
        finally:
            proxy.shutdown()
            proxy.server_close()
            proxy_thread.join(timeout=5)

        try:
            if screenshot_bytes is None:
                with open(screenshot_path, 'rb') as screenshot_file:
                    screenshot_bytes = screenshot_file.read()
            screenshot_upload = SimpleUploadedFile(
                'website-screenshot.png',
                screenshot_bytes,
                content_type='image/png',
            )
            return _compress_uploaded_image(screenshot_upload, (1600, 1000))
        except (OSError, ValidationError) as error:
            raise ScreenshotCaptureError(
                'The browser did not produce a valid screenshot.'
            ) from error

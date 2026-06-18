/**
 * API Key 加密存储模块
 * 使用 AES-256-CBC 加密，密钥从环境变量读取
 * 实盘默认关闭，API Key 加密存储不明文显示
 */

import CryptoJS from 'crypto-js';

const ENCRYPTION_KEY = process.env.XUANJING_ENCRYPTION_KEY || 'xuanjing-quant-default-key-change-in-prod';

/**
 * 加密 API Key
 */
export function encryptApiKey(plaintext: string): string {
  return CryptoJS.AES.encrypt(plaintext, ENCRYPTION_KEY).toString();
}

/**
 * 解密 API Key
 */
export function decryptApiKey(ciphertext: string): string {
  const bytes = CryptoJS.AES.decrypt(ciphertext, ENCRYPTION_KEY);
  return bytes.toString(CryptoJS.enc.Utf8);
}

/**
 * 生成显示用掩码
 * 例如: "abc123xyz" -> "abc***xyz"
 */
export function maskApiKey(apiKey: string): string {
  if (apiKey.length <= 6) return '***';
  const prefix = apiKey.slice(0, 3);
  const suffix = apiKey.slice(-3);
  return `${prefix}***${suffix}`;
}

/**
 * 验证 API Key 格式（基础校验）
 */
export function validateApiKeyFormat(key: string, secret: string): { valid: boolean; errors: string[] } {
  const errors: string[] = [];
  if (!key || key.trim().length < 8) {
    errors.push('API Key 长度不足');
  }
  if (!secret || secret.trim().length < 8) {
    errors.push('API Secret 长度不足');
  }
  return { valid: errors.length === 0, errors };
}

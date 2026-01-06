"""
TranslateProject - PDF Image Handling
======================================
Handles image detection, captioning, and masking for PDF translation.
"""

from dataclasses import dataclass
from typing import List, Tuple, Optional, Callable, Union
from pathlib import Path

import cv2
import numpy as np


@dataclass
class ImageInfo:
    """Information about an image in a PDF."""
    page_index: int
    bbox: Tuple[float, float, float, float]  # x0, y0, x1, y1
    image_index: int
    width: int
    height: int


class ImageDetector:
    """
    Detects images in PDF pages using PyMuPDF.
    """

    def __init__(self):
        pass

    def detect_images(self, pdf_path: Union[str, Path]) -> List[ImageInfo]:
        """
        Detect all images in a PDF document.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            List of ImageInfo objects
        """
        try:
            import fitz
        except ImportError:
            return []

        images = []
        doc = fitz.open(pdf_path)

        for page_index in range(len(doc)):
            page = doc[page_index]

            # Get all images on the page
            image_list = page.get_images(full=True)

            for img_index, img_info in enumerate(image_list):
                # img_info format: (xref, smask, width, height, bpc, colorspace, alt. colorspace, name, filter)
                xref = img_info[0]
                width = img_info[2]
                height = img_info[3]

                # Get image bbox
                try:
                    rect = page.get_image_bbox(xref)
                    bbox = (rect.x0, rect.y0, rect.x1, rect.y1)
                except:
                    # Fallback: no bbox available
                    bbox = (0, 0, width, height)

                images.append(ImageInfo(
                    page_index=page_index,
                    bbox=bbox,
                    image_index=img_index,
                    width=width,
                    height=height
                ))

        doc.close()
        return images


class ImageCaptioner:
    """
    Generates captions for images using translation.
    """

    def __init__(self, translate_func: Callable[[str], str]):
        self.translate_func = translate_func

    def generate_caption(self, image_info: ImageInfo) -> str:
        """
        Generate a translated caption for an image.

        Args:
            image_info: Image information

        Returns:
            Translated caption text
        """
        # Simple caption based on image dimensions
        width, height = image_info.width, image_info.height
        aspect_ratio = width / height if height > 0 else 1.0

        if aspect_ratio > 1.5:
            base_caption = "Wide image"
        elif aspect_ratio < 0.67:
            base_caption = "Tall image"
        else:
            base_caption = "Image"

        # Translate the caption
        return self.translate_func(base_caption)


class ImageMasker:
    """
    Applies masking to images (stub implementation for future LaMa integration).
    """

    def __init__(self):
        pass

    def make_mask(self, image: np.ndarray, bbox: Tuple[int, int, int, int]) -> Tuple[np.ndarray, np.ndarray]:
        """
        Create a mask for the given bbox area on the image.

        Args:
            image: Input image as numpy array
            bbox: Bounding box (x0, y0, x1, y1)

        Returns:
            Tuple of (masked_image, mask)
        """
        if image is None or len(image.shape) < 2:
            # Return empty arrays if invalid input
            empty = np.zeros((1, 1, 3), dtype=np.uint8) if len(image.shape) == 3 else np.zeros((1, 1), dtype=np.uint8)
            return empty, np.zeros((1, 1), dtype=np.uint8)

        # Create a copy of the image
        masked_image = image.copy()

        # Extract bbox coordinates
        x0, y0, x1, y1 = bbox

        # Ensure coordinates are within image bounds
        height, width = image.shape[:2]
        x0 = max(0, min(x0, width))
        y0 = max(0, min(y0, height))
        x1 = max(0, min(x1, width))
        y1 = max(0, min(y1, height))

        # Create mask (white out the bbox area)
        if y1 > y0 and x1 > x0:
            masked_image[y0:y1, x0:x1] = 255  # White out

        # Create binary mask (1 where masked, 0 elsewhere)
        mask = np.zeros((height, width), dtype=np.uint8)
        if y1 > y0 and x1 > x0:
            mask[y0:y1, x0:x1] = 1

        return masked_image, mask


class InpaintingProvider:
    """
    Provider for image inpainting (placeholder for future LaMa integration).
    """

    def __init__(self, mode: str = "none"):
        """
        Initialize inpainting provider.

        Args:
            mode: "none", "mask", or "lama"
        """
        self.mode = mode

    def inpaint(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """
        Perform inpainting on the image using the mask.

        Args:
            image: Input image
            mask: Binary mask (1 = area to inpaint)

        Returns:
            Inpainted image

        Raises:
            NotImplementedError: If LaMa mode is selected
        """
        if self.mode == "none":
            return image  # No-op
        elif self.mode == "mask":
            # Already masked, return as-is
            return image
        elif self.mode == "lama":
            raise NotImplementedError("LaMa inpainting not implemented")
        else:
            return image
